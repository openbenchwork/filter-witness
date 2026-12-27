from __future__ import annotations

import pytest

from filter_witness.filters import validate_chroma_where, validate_qdrant_filter

pytest.importorskip("llama_index")


def test_translate_llamaindex_cases_and_capability_gaps():
    from filter_witness.adapters import adapter_pairs, translate_llamaindex_cases

    translations = translate_llamaindex_cases()
    assert len(translations) == 19
    by_id = {item.id: item for item in translations}
    assert by_id["adapter-01-eq-str"].source_filter == {"color": {"$eq": "red"}}
    assert by_id["adapter-01-eq-str"].destination_filter == {
        "must": [{"key": "color", "match": {"value": "red"}}]
    }
    assert by_id["adapter-02-ne-str"].destination_filter == {
        "must": [{"key": "color", "match": {"except": ["red"]}}]
    }
    assert by_id["adapter-03-in-str-list"].destination_filter == {
        "must": [{"key": "color", "match": {"any": ["red", "blue"]}}]
    }
    assert by_id["adapter-04-nin-str-list"].destination_filter == {
        "must": [{"key": "color", "match": {"except": ["red", "blue"]}}]
    }
    assert by_id["adapter-09-eq-int"].destination_filter == {
        "must": [{"key": "score", "match": {"value": 5}}]
    }
    assert by_id["adapter-10-eq-float"].destination_filter == {
        "must": [{"key": "score", "range": {"gte": 5.0, "lte": 5.0}}]
    }
    assert by_id["adapter-05-gt-int"].destination_filter == {
        "must": [{"key": "score", "range": {"gt": 5.0}}]
    }
    assert by_id["adapter-13-and-two-eq"].source_filter == {
        "$and": [{"color": {"$eq": "red"}}, {"tenant": {"$eq": "a"}}]
    }
    assert by_id["adapter-13-and-two-eq"].destination_filter == {
        "must": [
            {"key": "color", "match": {"value": "red"}},
            {"key": "tenant", "match": {"value": "a"}},
        ]
    }
    nested = by_id["adapter-15-nested-and-or"].destination_filter
    assert nested is not None
    validate_chroma_where(by_id["adapter-15-nested-and-or"].source_filter)
    validate_qdrant_filter(nested)

    for gap_id in (
        "adapter-16-is-empty",
        "adapter-17-contains",
        "adapter-18-not-condition",
        "adapter-19-text-match",
    ):
        item = by_id[gap_id]
        assert item.source_filter is None
        assert item.source_error is not None
    assert by_id["adapter-16-is-empty"].destination_filter is not None
    assert by_id["adapter-17-contains"].destination_filter is None
    assert by_id["adapter-18-not-condition"].destination_filter is not None
    assert by_id["adapter-19-text-match"].destination_filter is not None

    pairs = adapter_pairs(translations)
    assert len(pairs) == 15
    assert all(pair.category == "adapter" for pair in pairs)
    assert all(pair.expected is None for pair in pairs)
    assert all(pair.adapter_input for pair in pairs)


def test_llamaindex_pairs_all_differ_under_reference_model():
    from filter_witness.adapters import adapter_pairs, translate_llamaindex_cases
    from filter_witness.checker import check_pair
    from filter_witness.engines import ReferenceChromaEngine, ReferenceQdrantEngine

    pairs = adapter_pairs(translate_llamaindex_cases())
    results = [
        check_pair(pair, ReferenceChromaEngine(), ReferenceQdrantEngine())
        for pair in pairs
    ]
    assert sum(1 for result in results if result["verdict"] == "different") >= 2
    assert all(result["status"] == "different" for result in results)
    assert all(
        result["primary_witness"] is not None and result["primary_witness"]["verified"]
        for result in results
    )
