from __future__ import annotations

import pytest

from filter_witness.checker import check_pair
from filter_witness.corpus import builtin_pairs
from filter_witness.engines import ChromaEngine, EngineError, QdrantEngine
from filter_witness.reporting import corpus_criteria
from filter_witness.semantics import chroma_matches, qdrant_matches

pytestmark = pytest.mark.live

chromadb = pytest.importorskip("chromadb")


@pytest.fixture(scope="module")
def live_engines():
    chroma = ChromaEngine()
    try:
        qdrant = QdrantEngine()
    except EngineError as exc:
        pytest.skip(f"Qdrant server not available: {exc}")
    return chroma, qdrant


def _records():
    return [
        {"pk": "missing"},
        {"pk": "red", "color": "red"},
        {"pk": "blue", "color": "blue"},
        {"pk": "arr_red", "color": ["red"]},
        {"pk": "arr_rb", "color": ["red", "blue"]},
        {"pk": "arr_bg", "color": ["blue", "green"]},
        {"pk": "int5", "score": 5},
        {"pk": "float5", "score": 5.0},
        {"pk": "arr_int", "score": [1, 2]},
        {"pk": "int6", "score": 6},
        {"pk": "bool_t", "flag": True},
        {"pk": "arr_bool", "flag": [True]},
    ]


def test_live_engine_semantics_match_reference_model(live_engines):
    chroma, qdrant = live_engines
    records = _records()
    pairs = [
        ({"color": {"$eq": "red"}}, {"must": [{"key": "color", "match": {"value": "red"}}]}),
        ({"color": {"$ne": "red"}}, {"must": [{"key": "color", "match": {"except": ["red"]}}]}),
        ({"color": {"$contains": "red"}}, {"must": [{"key": "color", "match": {"any": ["red"]}}]}),
        ({"score": {"$eq": 5}}, {"must": [{"key": "score", "match": {"value": 5}}]}),
        ({"score": {"$gt": 5}}, {"must": [{"key": "score", "range": {"gt": 5}}]}),
        ({"$and": [{"score": {"$gte": 2}}, {"score": {"$lte": 5}}]}, None),
        ({"flag": {"$eq": True}}, {"must": [{"key": "flag", "match": {"value": True}}]}),
        (
            {"$or": [{"color": {"$eq": "red"}}, {"color": {"$contains": "red"}}]},
            {"must": [{"key": "color", "match": {"value": "red"}}]},
        ),
        (None, {"must": [{"is_empty": {"key": "color"}}]}),
    ]
    for where, qfilter in pairs:
        chroma_set = chroma.eligible(records, where)
        qdrant_set = qdrant.eligible(records, qfilter)
        model_chroma = {
            index for index, record in enumerate(records) if chroma_matches(where, record)
        }
        model_qdrant = {
            index for index, record in enumerate(records) if qdrant_matches(qfilter, record)
        }
        assert chroma_set == model_chroma, (where, chroma_set, model_chroma)
        assert qdrant_set == model_qdrant, (qfilter, qdrant_set, model_qdrant)


def test_live_full_corpus_detects_all_and_clears_controls(live_engines):
    chroma, qdrant = live_engines
    results = [
        check_pair(pair, chroma, qdrant, include_reference_check=True)
        for pair in builtin_pairs()
    ]
    criteria = corpus_criteria(results)
    assert criteria["success"] is True, criteria
    assert criteria["incorrect_detected"] == 30
    assert criteria["controls_clean"] == 30
    assert criteria["false_alarms"] == 0
    assert criteria["errors"] == 0
    assert criteria["reference_model_agrees"] is True
    by_id = {result["id"]: result for result in results}
    for result in results:
        assert result["error"] is None
        if result["verdict"] == "different":
            witness = result["primary_witness"]
            assert witness["verified"] is True
            assert witness["isolated_source_eligible"] != witness["isolated_destination_eligible"]
    doc = by_id["doc-01-not-contains-match-except"]
    assert [item["differs"] for item in doc["highlights"]] == [True, True, True]
    assert doc["highlights"][0]["metadata"] == {"color": ["red", "blue"]}
    assert doc["highlights"][0]["source_eligible"] is False
    assert doc["highlights"][0]["destination_eligible"] is True


def test_live_chroma_engine_does_not_leak_between_evaluations(live_engines):
    chroma, qdrant = live_engines
    by_id = {pair.id: pair for pair in builtin_pairs()}
    # These two pairs previously triggered Chroma 1.5.9's shared ephemeral
    # metadata leak when collections were rapidly created/deleted.
    check_pair(by_id["inc-01-eq-array"], chroma, qdrant)
    check_pair(by_id["inc-02-in-array"], chroma, qdrant)
    result = check_pair(
        by_id["ctl-07-eq-bool-true-identity"],
        chroma,
        qdrant,
        include_reference_check=True,
    )
    assert result["status"] == "clean", result
    assert result["verdict"] == "equivalent"
    assert result["reference_check"]["chroma_agrees"] is True


def test_live_llamaindex_adapter_discrepancies(live_engines):
    pytest.importorskip("llama_index")
    from filter_witness.adapters import adapter_pairs, translate_llamaindex_cases

    chroma, qdrant = live_engines
    translations = translate_llamaindex_cases()
    pairs = adapter_pairs(translations)
    results = [
        check_pair(pair, chroma, qdrant, include_reference_check=True) for pair in pairs
    ]
    assert len(translations) == 19
    assert len(pairs) == 15
    assert sum(1 for item in translations if item.source_error or item.destination_error) == 4
    assert sum(1 for result in results if result["verdict"] == "different") >= 2
    assert all(result["verdict"] == "different" for result in results)
    assert all(result["error"] is None for result in results)
    assert all(
        result["primary_witness"]["verified"] is True for result in results
    )
    assert all(
        result["reference_check"]["chroma_agrees"] is True
        and result["reference_check"]["qdrant_agrees"] is True
        for result in results
    )
    by_id = {result["id"]: result for result in results}
    assert by_id["adapter-01-eq-str"]["primary_witness"]["metadata"] == {"color": ["red"]}
    assert by_id["adapter-01-eq-str"]["primary_witness"]["source_eligible"] is False
    assert by_id["adapter-01-eq-str"]["primary_witness"]["destination_eligible"] is True
    assert by_id["adapter-02-ne-str"]["primary_witness"]["metadata"] == {}
    assert by_id["adapter-09-eq-int"]["primary_witness"]["metadata"] == {"score": 5.0}
