"""Live Chroma/Qdrant engines and pure-Python reference engines."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import uuid
from typing import Any, Sequence

from .filters import validate_chroma_where, validate_qdrant_filter
from .models import DEFAULT_VECTOR
from .semantics import chroma_matches, qdrant_matches

DEFAULT_QDRANT_URL = "http://127.0.0.1:16333"


class EngineError(RuntimeError):
    """An engine could not be reached or returned an infrastructure failure."""


class EngineFilterError(EngineError):
    """A live engine rejected a filter or failed while evaluating one."""


def _collection_name(prefix: str, counter: int) -> str:
    return f"fw_{prefix}_{os.getpid()}_{counter}_{uuid.uuid4().hex[:8]}"


class ChromaEngine:
    name = "chroma"

    def __init__(self) -> None:
        try:
            from importlib.metadata import version

            import chromadb
            from chromadb.api.shared_system_client import SharedSystemClient
        except ImportError as exc:  # pragma: no cover - optional dependency path
            raise EngineError(
                "chromadb is not installed; install the 'engines' extra "
                "(uv sync --extra engines)"
            ) from exc
        self._chromadb = chromadb
        self._shared_system = SharedSystemClient
        self.version = version("chromadb")
        self._counter = 0

    def eligible(self, metadatas: Sequence[dict[str, Any]], where: dict[str, Any] | None) -> set[int]:
        validate_chroma_where(where)
        self._counter += 1
        name = _collection_name("chroma", self._counter)
        # Chroma 1.5.9's shared ephemeral system can leak metadata between
        # rapidly created/deleted collections in one process. A fresh system
        # per evaluation isolates each collection completely.
        self._shared_system.clear_system_cache()
        client = self._chromadb.EphemeralClient()
        try:
            collection = client.create_collection(name=name, embedding_function=None)
        except Exception as exc:  # pragma: no cover - infrastructure failure
            raise EngineError(f"could not create Chroma collection: {exc}") from exc
        try:
            ids = [str(index) for index in range(len(metadatas))]
            if ids:
                collection.add(
                    ids=ids,
                    metadatas=[dict(metadata) for metadata in metadatas],
                    embeddings=[list(DEFAULT_VECTOR) for _ in ids],
                )
            kwargs: dict[str, Any] = {"limit": max(len(ids), 1)}
            if where is not None:
                kwargs["where"] = where
            response = collection.get(**kwargs)
            returned_ids = response.get("ids", [])
            indices = {int(item) for item in returned_ids}
            if where is None and len(indices) != len(ids):
                raise EngineError(
                    f"Chroma returned {len(indices)} of {len(ids)} records for an unfiltered get"
                )
            return {index for index in indices if 0 <= index < len(metadatas)}
        except EngineError:
            raise
        except Exception as exc:
            raise EngineFilterError(
                f"Chroma failed while evaluating filter {where!r}: {type(exc).__name__}: {exc}"
            ) from exc
        finally:
            try:
                client.delete_collection(name)
            except Exception:
                pass
            self._shared_system.clear_system_cache()


class QdrantEngine:
    name = "qdrant"

    def __init__(self, url: str | None = None, timeout: float = 30.0) -> None:
        self.url = (
            url or os.environ.get("FILTER_WITNESS_QDRANT_URL") or DEFAULT_QDRANT_URL
        ).rstrip("/")
        self.timeout = timeout
        self._counter = 0
        status, payload = self._request("GET", "/")
        if status != 200 or not isinstance(payload, dict):
            raise EngineError(
                f"Qdrant at {self.url} is unavailable (status {status}): {payload!r}. "
                "Start qdrant/qdrant:v1.21.0 on 127.0.0.1:16333 or set FILTER_WITNESS_QDRANT_URL."
            )
        self.version = str(payload.get("version", "unknown"))

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(
            f"{self.url}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
                return int(response.status), json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            try:
                parsed: Any = json.loads(raw) if raw else None
            except json.JSONDecodeError:
                parsed = raw
            return int(exc.code), parsed
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise EngineError(f"cannot reach Qdrant at {self.url}: {exc}") from exc

    def eligible(self, metadatas: Sequence[dict[str, Any]], qfilter: dict[str, Any] | None) -> set[int]:
        validate_qdrant_filter(qfilter)
        self._counter += 1
        name = _collection_name("qdrant", self._counter)
        status, payload = self._request(
            "PUT",
            f"/collections/{name}",
            {"vectors": {"size": len(DEFAULT_VECTOR), "distance": "Cosine"}},
        )
        if status // 100 != 2:
            raise EngineError(f"Qdrant create collection failed ({status}): {payload!r}")
        try:
            points = [
                {
                    "id": index + 1,
                    "vector": list(DEFAULT_VECTOR),
                    "payload": dict(metadata),
                }
                for index, metadata in enumerate(metadatas)
            ]
            if points:
                status, payload = self._request(
                    "PUT", f"/collections/{name}/points?wait=true", {"points": points}
                )
                if status // 100 != 2:
                    raise EngineFilterError(f"Qdrant upsert failed ({status}): {payload!r}")
            body: dict[str, Any] = {
                "limit": max(len(metadatas), 1),
                "with_payload": False,
                "with_vector": False,
            }
            if qfilter is not None:
                body["filter"] = qfilter
            status, payload = self._request("POST", f"/collections/{name}/points/scroll", body)
            if status // 100 != 2 or not isinstance(payload, dict):
                raise EngineFilterError(f"Qdrant scroll failed ({status}): {payload!r}")
            points_result = payload.get("result", {}).get("points", [])
            indices = {int(point["id"]) - 1 for point in points_result}
            if qfilter is None and len(indices) != len(metadatas):
                raise EngineError(
                    f"Qdrant returned {len(indices)} of {len(metadatas)} records for an unfiltered scroll"
                )
            return {index for index in indices if 0 <= index < len(metadatas)}
        finally:
            try:
                self._request("DELETE", f"/collections/{name}")
            except EngineError:
                pass


class ReferenceChromaEngine:
    name = "chroma-reference"
    version = "model"

    def eligible(self, metadatas: Sequence[dict[str, Any]], where: dict[str, Any] | None) -> set[int]:
        return {
            index
            for index, metadata in enumerate(metadatas)
            if chroma_matches(where, metadata)
        }


class ReferenceQdrantEngine:
    name = "qdrant-reference"
    version = "model"

    def eligible(self, metadatas: Sequence[dict[str, Any]], qfilter: dict[str, Any] | None) -> set[int]:
        return {
            index
            for index, metadata in enumerate(metadatas)
            if qdrant_matches(qfilter, metadata)
        }
