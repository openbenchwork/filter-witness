from __future__ import annotations

from filter_witness.checker import check_pair
from filter_witness.corpus import builtin_pairs, corpus_pairs, documented_pairs
from filter_witness.engines import ReferenceChromaEngine, ReferenceQdrantEngine
from filter_witness.reporting import corpus_criteria, summarize_results


def test_corpus_counts_and_unique_ids():
    pairs = builtin_pairs()
    assert len(pairs) == 61
    assert len({pair.id for pair in pairs}) == 61
    assert sum(1 for pair in pairs if pair.category == "incorrect") == 30
    assert sum(1 for pair in pairs if pair.category == "control") == 30
    assert sum(1 for pair in pairs if pair.category == "documented") == 1
    assert len({pair.id for pair in corpus_pairs()}) == 60
    assert len(documented_pairs()) == 1
    assert all(pair.expected == "different" for pair in pairs if pair.category == "incorrect")
    assert all(pair.expected == "equivalent" for pair in pairs if pair.category == "control")


def test_corpus_feature_coverage():
    tags = {tag for pair in corpus_pairs() for tag in pair.tags}
    for required in (
        "equality",
        "in",
        "ne",
        "nin",
        "contains",
        "not_contains",
        "range",
        "array",
        "missing",
        "boolean",
        "multi-field",
        "boundary",
        "numeric",
    ):
        assert required in tags, required
    assert any("array" in pair.tags for pair in documented_pairs())
    assert len(documented_pairs()[0].highlights) == 3


def test_model_detects_all_incorrect_and_clears_controls():
    source = ReferenceChromaEngine()
    destination = ReferenceQdrantEngine()
    results = [
        check_pair(pair, source, destination, include_reference_check=True)
        for pair in builtin_pairs()
    ]
    by_id = {result["id"]: result for result in results}
    for result in results:
        if result["category"] == "incorrect":
            assert result["status"] == "detected", result
        elif result["category"] == "control":
            assert result["status"] == "clean", result
        else:
            assert result["status"] == "detected", result
        assert result["error"] is None
        assert result["reference_check"]["chroma_agrees"] is True
        assert result["reference_check"]["qdrant_agrees"] is True
        if result["verdict"] == "different":
            witness = result["primary_witness"]
            assert witness["verified"] is True
            assert witness["source_eligible"] != witness["destination_eligible"]
    summary = summarize_results(results)
    assert summary["errors"] == 0
    assert summary["by_category"]["incorrect"]["detected"] == 30
    assert summary["by_category"]["control"]["false_alarms"] == 0
    criteria = corpus_criteria(results)
    assert criteria["success"] is True
    # Spot-check minimal witnesses in several semantic categories.
    assert by_id["inc-01-eq-array"]["primary_witness"]["metadata"] == {"color": ["red"]}
    assert by_id["inc-05-not-contains-as-match-except"]["primary_witness"]["metadata"] == {}
    assert by_id["inc-07-ne-as-match-except"]["primary_witness"]["metadata"] == {}
    assert by_id["inc-12-eq-int-as-match-value"]["primary_witness"]["metadata"] == {"score": 5.0}
    assert by_id["inc-16-gt-array"]["primary_witness"]["metadata"] == {"score": [6]}
    assert by_id["inc-23-range-bounded-array"]["primary_witness"]["metadata"] == {"score": [2]}
    assert by_id["inc-29-multifield-dropped-condition"]["primary_witness"]["metadata"] == {
        "color": "red"
    }
    assert by_id["inc-30-multifield-precedence"]["primary_witness"]["metadata"] == {"b": "y"}


def test_documented_highlights_mask_mechanism():
    pair = documented_pairs()[0]
    result = check_pair(pair, ReferenceChromaEngine(), ReferenceQdrantEngine())
    assert result["status"] == "detected"
    assert result["primary_witness"]["metadata"] == {}
    array_highlight = result["highlights"][0]
    assert array_highlight["metadata"] == {"color": ["red", "blue"]}
    assert array_highlight["source_eligible"] is False
    assert array_highlight["destination_eligible"] is True
    assert array_highlight["differs"] is True
    scalar_highlight = result["highlights"][1]
    assert scalar_highlight["metadata"] == {"color": "red"}
    assert scalar_highlight["source_eligible"] is True
    assert scalar_highlight["destination_eligible"] is False
    assert scalar_highlight["differs"] is True
    missing_highlight = result["highlights"][2]
    assert missing_highlight["metadata"] == {}
    assert missing_highlight["source_eligible"] is True
    assert missing_highlight["destination_eligible"] is False
    assert missing_highlight["differs"] is True
    assert len(result["highlights"]) == 3
