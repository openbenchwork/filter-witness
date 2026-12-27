from __future__ import annotations

from typing import Any

from filter_witness.checker import check_pair
from filter_witness.engines import EngineError, ReferenceChromaEngine, ReferenceQdrantEngine
from filter_witness.models import FilterPair


class FixedEngine:
    def __init__(self, name: str, sets: list[set[int]], version: str = "fixed") -> None:
        self.name = name
        self.version = version
        self.sets = list(sets)
        self.calls = 0

    def eligible(self, metadatas: Any, filter_obj: Any) -> set[int]:
        del metadatas, filter_obj
        result = self.sets[min(self.calls, len(self.sets) - 1)]
        self.calls += 1
        return set(result)


class FailingEngine:
    name = "failing"
    version = "0"

    def eligible(self, metadatas: Any, filter_obj: Any) -> set[int]:
        del metadatas, filter_obj
        raise EngineError("backend unavailable")


class InvalidEngine:
    name = "invalid"
    version = "0"

    def eligible(self, metadatas: Any, filter_obj: Any) -> set[int]:
        del metadatas, filter_obj
        return {999}


def _pair(expected: str | None) -> FilterPair:
    return FilterPair(
        id="test-pair",
        category="incorrect" if expected == "different" else "control",
        title="test",
        source_filter={"color": {"$eq": "red"}},
        destination_filter={"must": [{"key": "color", "match": {"value": "red"}}]},
        expected=expected,
    )


def test_equivalent_engines_on_incorrect_pair_is_missed():
    engine = FixedEngine("same", [{0, 1}])
    result = check_pair(_pair("different"), engine, engine)
    assert result["verdict"] == "equivalent"
    assert result["status"] == "missed"
    assert result["difference_count"] == 0


def test_equivalent_engines_on_control_is_clean():
    engine = FixedEngine("same", [{0, 1}])
    result = check_pair(_pair("equivalent"), engine, engine)
    assert result["verdict"] == "equivalent"
    assert result["status"] == "clean"


def test_different_engines_on_control_is_false_alarm():
    source = FixedEngine("source", [{0}, set()])
    destination = FixedEngine("destination", [{0, 1}, {0}])
    result = check_pair(_pair("equivalent"), source, destination)
    assert result["verdict"] == "different"
    assert result["status"] == "false_alarm"
    assert result["primary_witness"]["verified"] is True


def test_different_engines_on_incorrect_pair_is_detected_with_witness():
    source = FixedEngine("source", [{0, 1}, set()])
    destination = FixedEngine("destination", [{0, 1, 2}, {0}])
    result = check_pair(_pair("different"), source, destination)
    assert result["status"] == "detected"
    witness = result["primary_witness"]
    assert witness["metadata"] == {"color": "red"}
    assert witness["source_eligible"] is False
    assert witness["destination_eligible"] is True
    assert witness["verified"] is True
    assert witness["isolated_source_eligible"] is False
    assert witness["isolated_destination_eligible"] is True


def test_verification_mismatch_is_reported_as_error():
    # Batch reports a difference, but isolated witness evaluation agrees.
    source = FixedEngine("source", [{0}, {0}])
    destination = FixedEngine("destination", [{0, 1}, {0}])
    result = check_pair(_pair("different"), source, destination)
    assert result["status"] == "verification_error"
    assert "verification failed" in result["error"]


def test_engine_error_and_out_of_range_indices_are_errors():
    result = check_pair(_pair("different"), FailingEngine(), FailingEngine())
    assert result["status"] == "engine_error"
    assert "backend unavailable" in result["error"]
    result2 = check_pair(_pair("different"), InvalidEngine(), FixedEngine("d", [set()]))
    assert result2["status"] == "verification_error"
    assert "out-of-range" in result2["error"]


def test_invalid_filter_is_reported_without_calling_engine():
    pair = FilterPair(
        id="bad",
        category="incorrect",
        title="bad",
        source_filter={"color": {"$bogus": 1}},
        destination_filter=None,
        expected="different",
    )
    result = check_pair(pair, ReferenceChromaEngine(), ReferenceQdrantEngine())
    assert result["status"] == "invalid_filter"
    assert "FilterFormatError" in result["error"]


def test_reference_check_and_unknown_expected():
    pair = FilterPair(
        id="unknown",
        category="adapter",
        title="unknown",
        source_filter={"color": {"$eq": "red"}},
        destination_filter={"must": [{"key": "color", "match": {"value": "red"}}]},
        expected=None,
    )
    result = check_pair(
        pair,
        ReferenceChromaEngine(),
        ReferenceQdrantEngine(),
        include_reference_check=True,
    )
    assert result["status"] == "different"
    assert result["verdict"] == "different"
    assert result["reference_check"]["chroma_agrees"] is True
    assert result["reference_check"]["qdrant_agrees"] is True
    # Array witness proves the engines differ even though both are reference engines.
    assert result["primary_witness"]["metadata"] == {"color": ["red"]}


def test_reference_check_skips_unimplemented_text_match():
    from filter_witness.checker import _reference_check

    pair = FilterPair(
        id="text",
        category="documented",
        title="text",
        source_filter={"color": {"$eq": "red"}},
        destination_filter={"must": [{"key": "color", "match": {"text": "red"}}]},
    )
    check = _reference_check(
        pair,
        [{"color": "red"}, {"color": "blue"}],
        {0},
        {0},
    )
    assert "skipped" in check
    assert "match.text" in check["skipped"]
