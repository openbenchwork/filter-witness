"""Counterexample checker: generate candidates and compare live engine eligibility."""

from __future__ import annotations

import time
from typing import Any

from .candidates import generate_candidates
from .filters import FilterFormatError
from .models import PAD_KEY, FilterPair
from .semantics import chroma_matches, qdrant_matches


class VerificationError(RuntimeError):
    """An isolated witness check disagreed with the batch engine result."""


def _status_for(expected: str | None, verdict: str) -> str:
    if expected == "different":
        return "detected" if verdict == "different" else "missed"
    if expected == "equivalent":
        return "false_alarm" if verdict == "different" else "clean"
    return "different" if verdict == "different" else "equivalent"


def _padded_record(record: dict[str, Any]) -> dict[str, Any]:
    return dict(record) if record else {PAD_KEY: "1"}


def _reference_check(
    pair: FilterPair,
    metadatas: list[dict[str, Any]],
    source_eligible: set[int],
    destination_eligible: set[int],
) -> dict[str, Any]:
    try:
        model_source = {
            index for index, metadata in enumerate(metadatas) if chroma_matches(pair.source_filter, metadata)
        }
        model_destination = {
            index
            for index, metadata in enumerate(metadatas)
            if qdrant_matches(pair.destination_filter, metadata)
        }
    except NotImplementedError as exc:
        return {"skipped": str(exc)}
    return {
        "checked": len(metadatas),
        "chroma_agrees": model_source == source_eligible,
        "qdrant_agrees": model_destination == destination_eligible,
        "chroma_model_count": len(model_source),
        "qdrant_model_count": len(model_destination),
    }


def check_pair(
    pair: FilterPair,
    source_engine: Any,
    destination_engine: Any,
    *,
    max_candidates: int = 600,
    verify_witnesses: int = 3,
    include_reference_check: bool = False,
) -> dict[str, Any]:
    """Check one paired Chroma/Qdrant filter against both engines."""

    started = time.monotonic()
    base: dict[str, Any] = {
        "id": pair.id,
        "category": pair.category,
        "title": pair.title,
        "tags": list(pair.tags),
        "expected": pair.expected,
        "provenance": pair.provenance,
        "adapter_input": pair.adapter_input,
        "source_engine": {
            "name": getattr(source_engine, "name", "chroma"),
            "version": str(getattr(source_engine, "version", "")),
        },
        "destination_engine": {
            "name": getattr(destination_engine, "name", "qdrant"),
            "version": str(getattr(destination_engine, "version", "")),
        },
        "source_filter": pair.source_filter,
        "destination_filter": pair.destination_filter,
        "duration_s": 0.0,
        "error": None,
    }
    try:
        candidates = generate_candidates(
            pair.source_filter,
            pair.destination_filter,
            max_candidates=max_candidates,
        )
        metadatas = [candidate.engine_metadata for candidate in candidates]
        source_eligible = set(source_engine.eligible(metadatas, pair.source_filter))
        destination_eligible = set(destination_engine.eligible(metadatas, pair.destination_filter))
        valid_indices = set(range(len(candidates)))
        if not source_eligible <= valid_indices or not destination_eligible <= valid_indices:
            raise VerificationError("engine returned an out-of-range candidate index")
        difference = sorted(source_eligible ^ destination_eligible)

        witnesses: list[dict[str, Any]] = []
        if difference:
            selected = difference[: max(1, verify_witnesses)]
            mini_metadatas = [metadatas[index] for index in selected]
            mini_source = set(source_engine.eligible(mini_metadatas, pair.source_filter))
            mini_destination = set(
                destination_engine.eligible(mini_metadatas, pair.destination_filter)
            )
            mini_valid = set(range(len(mini_metadatas)))
            if not mini_source <= mini_valid or not mini_destination <= mini_valid:
                raise VerificationError(
                    "engine returned an out-of-range candidate index during isolated verification"
                )
            for local_index, candidate_index in enumerate(selected):
                source_flag = candidate_index in source_eligible
                destination_flag = candidate_index in destination_eligible
                isolated_source = local_index in mini_source
                isolated_destination = local_index in mini_destination
                verified = (
                    isolated_source == source_flag
                    and isolated_destination == destination_flag
                    and isolated_source != isolated_destination
                )
                witness = {
                    "metadata": candidates[candidate_index].metadata,
                    "engine_metadata": candidates[candidate_index].engine_metadata,
                    "padded_for_chroma_nonempty_rule": PAD_KEY in candidates[candidate_index].engine_metadata,
                    "cost": list(candidates[candidate_index].cost),
                    "source_eligible": source_flag,
                    "destination_eligible": destination_flag,
                    "isolated_source_eligible": isolated_source,
                    "isolated_destination_eligible": isolated_destination,
                    "verified": verified,
                }
                witnesses.append(witness)
            if not witnesses[0]["verified"]:
                raise VerificationError(
                    f"isolated witness verification failed for {pair.id}: {witnesses[0]!r}"
                )

        highlights: list[dict[str, Any]] = []
        if pair.highlights:
            highlight_metadatas = [_padded_record(record) for record in pair.highlights]
            highlight_source = set(
                source_engine.eligible(highlight_metadatas, pair.source_filter)
            )
            highlight_destination = set(
                destination_engine.eligible(highlight_metadatas, pair.destination_filter)
            )
            for index, record in enumerate(pair.highlights):
                source_flag = index in highlight_source
                destination_flag = index in highlight_destination
                highlights.append(
                    {
                        "metadata": record,
                        "source_eligible": source_flag,
                        "destination_eligible": destination_flag,
                        "differs": source_flag != destination_flag,
                    }
                )

        verdict = "different" if difference else "equivalent"
        reference = (
            _reference_check(pair, metadatas, source_eligible, destination_eligible)
            if include_reference_check
            else None
        )
        return base | {
            "verdict": verdict,
            "status": _status_for(pair.expected, verdict),
            "candidates_tested": len(candidates),
            "source_eligible_count": len(source_eligible),
            "destination_eligible_count": len(destination_eligible),
            "difference_count": len(difference),
            "witnesses": witnesses,
            "primary_witness": witnesses[0] if witnesses else None,
            "highlights": highlights,
            "reference_check": reference,
            "duration_s": round(time.monotonic() - started, 4),
        }
    except FilterFormatError as exc:
        return base | {
            "verdict": "error",
            "status": "invalid_filter",
            "error": f"{type(exc).__name__}: {exc}",
            "duration_s": round(time.monotonic() - started, 4),
        }
    except Exception as exc:  # EngineError, VerificationError, or unexpected failure
        status = "verification_error" if isinstance(exc, VerificationError) else "engine_error"
        return base | {
            "verdict": "error",
            "status": status,
            "error": f"{type(exc).__name__}: {exc}",
            "duration_s": round(time.monotonic() - started, 4),
        }
