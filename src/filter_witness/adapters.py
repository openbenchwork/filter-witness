"""Real LlamaIndex Chroma/Qdrant filter translator experiments.

The translation helpers invoked here are the same functions called by the
LlamaIndex Chroma and Qdrant vector stores when they receive ``MetadataFilters``
from a query. The adapters extra pins the exact package versions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class AdaptersUnavailable(RuntimeError):
    """Raised when optional LlamaIndex adapter packages are not installed."""


@dataclass(frozen=True)
class AdapterTranslation:
    id: str
    title: str
    tags: tuple[str, ...]
    input: dict[str, Any]
    source_filter: dict[str, Any] | None
    source_error: str | None
    destination_filter: dict[str, Any] | None
    destination_error: str | None
    chroma_version: str
    qdrant_store_version: str
    core_version: str
    qdrant_client_version: str
    chromadb_version: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "tags": list(self.tags),
            "input": self.input,
            "source_engine": "chroma",
            "source_translator": (
                "llama_index.vector_stores.chroma.base._to_chroma_filter"
            ),
            "source_version": self.chroma_version,
            "source_filter": self.source_filter,
            "source_error": self.source_error,
            "destination_engine": "qdrant",
            "destination_translator": (
                "llama_index.vector_stores.qdrant.base.QdrantVectorStore._build_subfilter"
            ),
            "destination_version": self.qdrant_store_version,
            "destination_filter": self.destination_filter,
            "destination_error": self.destination_error,
            "versions": {
                "llama-index-core": self.core_version,
                "llama-index-vector-stores-chroma": self.chroma_version,
                "llama-index-vector-stores-qdrant": self.qdrant_store_version,
                "qdrant-client": self.qdrant_client_version,
                "chromadb": self.chromadb_version,
            },
        }


def _serialize_metadata_filters(filters: Any) -> dict[str, Any]:
    items: list[Any] = []
    for item in filters.filters:
        if hasattr(item, "filters") and hasattr(item, "condition"):
            items.append(_serialize_metadata_filters(item))
            continue
        operator = getattr(item, "operator", None)
        items.append(
            {
                "key": item.key,
                "operator": operator.value if hasattr(operator, "value") else operator,
                "value": item.value,
            }
        )
    condition = getattr(filters, "condition", None)
    return {
        "condition": condition.value if hasattr(condition, "value") else condition,
        "filters": items,
    }


def build_llamaindex_cases() -> list[Any]:
    """Construct the MetadataFilters inputs used for adapter translation checks."""

    try:
        from llama_index.core.vector_stores.types import (
            FilterCondition,
            FilterOperator,
            MetadataFilter,
            MetadataFilters,
        )
    except ImportError as exc:  # pragma: no cover - optional dependency path
        raise AdaptersUnavailable(
            "llama-index packages are not installed; install the 'adapters' extra"
        ) from exc

    and_condition = FilterCondition.AND
    or_condition = FilterCondition.OR
    not_condition = FilterCondition.NOT
    eq = FilterOperator.EQ
    ne = FilterOperator.NE
    gt = FilterOperator.GT
    gte = FilterOperator.GTE
    lt = FilterOperator.LT
    lte = FilterOperator.LTE
    in_op = FilterOperator.IN
    nin_op = FilterOperator.NIN
    is_empty = FilterOperator.IS_EMPTY
    contains = FilterOperator.CONTAINS
    text_match = FilterOperator.TEXT_MATCH

    def mf(key: str, operator: Any, value: Any) -> Any:
        return MetadataFilter(key=key, operator=operator, value=value)

    def mfs(items: list[Any], condition: Any = and_condition) -> Any:
        return MetadataFilters(filters=items, condition=condition)

    cases: list[tuple[str, str, tuple[str, ...], Any]] = [
        (
            "adapter-01-eq-str",
            "MetadataFilter(color == 'red')",
            ("equality", "array"),
            mfs([mf("color", eq, "red")]),
        ),
        (
            "adapter-02-ne-str",
            "MetadataFilter(color != 'red')",
            ("negation", "missing", "array"),
            mfs([mf("color", ne, "red")]),
        ),
        (
            "adapter-03-in-str-list",
            "MetadataFilter(color in ['red', 'blue'])",
            ("in", "array"),
            mfs([mf("color", in_op, ["red", "blue"])]),
        ),
        (
            "adapter-04-nin-str-list",
            "MetadataFilter(color nin ['red', 'blue'])",
            ("nin", "missing", "array"),
            mfs([mf("color", nin_op, ["red", "blue"])]),
        ),
        (
            "adapter-05-gt-int",
            "MetadataFilter(score > 5)",
            ("range", "array"),
            mfs([mf("score", gt, 5)]),
        ),
        (
            "adapter-06-gte-int",
            "MetadataFilter(score >= 5)",
            ("range", "array"),
            mfs([mf("score", gte, 5)]),
        ),
        (
            "adapter-07-lt-int",
            "MetadataFilter(score < 5)",
            ("range", "array"),
            mfs([mf("score", lt, 5)]),
        ),
        (
            "adapter-08-lte-int",
            "MetadataFilter(score <= 5)",
            ("range", "array"),
            mfs([mf("score", lte, 5)]),
        ),
        (
            "adapter-09-eq-int",
            "MetadataFilter(score == 5)",
            ("equality", "numeric"),
            mfs([mf("score", eq, 5)]),
        ),
        (
            "adapter-10-eq-float",
            "MetadataFilter(score == 5.0)",
            ("equality", "numeric", "array"),
            mfs([mf("score", eq, 5.0)]),
        ),
        (
            "adapter-11-gt-float",
            "MetadataFilter(rating > 4.5)",
            ("range", "numeric", "array"),
            mfs([mf("rating", gt, 4.5)]),
        ),
        (
            "adapter-12-in-int-list",
            "MetadataFilter(score in [5, 6])",
            ("in", "numeric"),
            mfs([mf("score", in_op, [5, 6])]),
        ),
        (
            "adapter-13-and-two-eq",
            "MetadataFilters(AND: color == 'red', tenant == 'a')",
            ("boolean", "multi-field", "array"),
            mfs([mf("color", eq, "red"), mf("tenant", eq, "a")]),
        ),
        (
            "adapter-14-or-two-eq",
            "MetadataFilters(OR: color == 'red', tenant == 'a')",
            ("boolean", "multi-field", "array"),
            mfs([mf("color", eq, "red"), mf("tenant", eq, "a")], or_condition),
        ),
        (
            "adapter-15-nested-and-or",
            "Nested MetadataFilters: color == 'red' AND (tenant == 'a' OR region == 'eu')",
            ("boolean", "nested", "multi-field"),
            mfs(
                [
                    mf("color", eq, "red"),
                    mfs([mf("tenant", eq, "a"), mf("region", eq, "eu")], or_condition),
                ]
            ),
        ),
        (
            "adapter-16-is-empty",
            "MetadataFilter(color is_empty)",
            ("is_empty", "capability-gap"),
            mfs([mf("color", is_empty, None)]),
        ),
        (
            "adapter-17-contains",
            "MetadataFilter(color contains 'red')",
            ("contains", "capability-gap"),
            mfs([mf("color", contains, "red")]),
        ),
        (
            "adapter-18-not-condition",
            "MetadataFilters(NOT: color == 'red')",
            ("negation", "capability-gap"),
            mfs([mf("color", eq, "red")], not_condition),
        ),
        (
            "adapter-19-text-match",
            "MetadataFilter(color text_match 'red')",
            ("text_match", "capability-gap"),
            mfs([mf("color", text_match, "red")]),
        ),
    ]
    return cases


def translate_llamaindex_cases() -> list[AdapterTranslation]:
    """Run the real LlamaIndex translator functions over the adapter cases."""

    try:
        from importlib.metadata import version

        from llama_index.vector_stores.chroma.base import _to_chroma_filter
        from llama_index.vector_stores.qdrant.base import QdrantVectorStore
    except ImportError as exc:  # pragma: no cover - optional dependency path
        raise AdaptersUnavailable(
            "llama-index packages are not installed; install the 'adapters' extra"
        ) from exc

    chroma_version = version("llama-index-vector-stores-chroma")
    qdrant_store_version = version("llama-index-vector-stores-qdrant")
    core_version = version("llama-index-core")
    qdrant_client_version = version("qdrant-client")
    chromadb_version = version("chromadb")
    dummy_qdrant = object.__new__(QdrantVectorStore)

    translations: list[AdapterTranslation] = []
    for case_id, title, tags, filters in build_llamaindex_cases():
        serialized = _serialize_metadata_filters(filters)
        chroma_filter: dict[str, Any] | None = None
        chroma_error: str | None = None
        try:
            chroma_filter = _to_chroma_filter(filters)
        except Exception as exc:
            chroma_error = f"{type(exc).__name__}: {exc}"

        qdrant_filter: dict[str, Any] | None = None
        qdrant_error: str | None = None
        try:
            model_filter = QdrantVectorStore._build_subfilter(dummy_qdrant, filters)
            qdrant_filter = model_filter.model_dump(
                mode="json", by_alias=True, exclude_none=True
            )
        except Exception as exc:
            qdrant_error = f"{type(exc).__name__}: {exc}"

        translations.append(
            AdapterTranslation(
                id=case_id,
                title=title,
                tags=tags,
                input=serialized,
                source_filter=chroma_filter,
                source_error=chroma_error,
                destination_filter=qdrant_filter,
                destination_error=qdrant_error,
                chroma_version=chroma_version,
                qdrant_store_version=qdrant_store_version,
                core_version=core_version,
                qdrant_client_version=qdrant_client_version,
                chromadb_version=chromadb_version,
            )
        )
    return translations


def adapter_pairs(translations: list[AdapterTranslation] | None = None) -> list[Any]:
    """Build FilterPairs for adapter cases where both translators returned filters."""

    from .models import FilterPair

    items = translations if translations is not None else translate_llamaindex_cases()
    pairs: list[FilterPair] = []
    for item in items:
        if item.source_filter is None or item.destination_filter is None:
            continue
        pairs.append(
            FilterPair(
                id=item.id,
                category="adapter",
                title=item.title,
                source_filter=item.source_filter,
                destination_filter=item.destination_filter,
                tags=item.tags,
                expected=None,
                provenance=(
                    f"llama-index-vector-stores-chroma=={item.chroma_version} "
                    f"vs llama-index-vector-stores-qdrant=={item.qdrant_store_version}; "
                    f"both translators received {item.input}"
                ),
                adapter_input=item.input,
            )
        )
    return pairs
