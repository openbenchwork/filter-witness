from __future__ import annotations

import pytest

from filter_witness.candidates import generate_candidates
from filter_witness.corpus import (
    c_eq,
    c_gt,
    c_in,
    c_or,
    e_atom,
    q_must,
    q_mv,
)
from filter_witness.filters import FilterFormatError
from filter_witness.models import PAD_KEY


def test_empty_filters_produce_single_padded_candidate():
    candidates = generate_candidates(None, None)
    assert len(candidates) == 1
    assert candidates[0].metadata == {}
    assert candidates[0].engine_metadata == {PAD_KEY: "1"}
    assert candidates[0].cost[0] == 0


def test_candidates_are_sorted_by_cost_and_deterministic():
    source = c_eq("color", "red")
    destination = q_must(q_mv("color", "red"))
    first = generate_candidates(source, destination)
    second = generate_candidates(source, destination)
    assert [item.metadata for item in first] == [item.metadata for item in second]
    costs = [item.cost for item in first]
    assert costs == sorted(costs)
    assert first[0].metadata == {}
    assert first[0].engine_metadata == {PAD_KEY: "1"}
    assert all(PAD_KEY not in item.metadata for item in first)
    assert any(item.metadata == {"color": "red"} for item in first)
    assert any(item.metadata == {"color": ["red"]} for item in first)
    assert any(item.metadata == {"color": ["red", "other"]} for item in first)


def test_variants_include_cross_types_and_neighbors_for_numeric_literals():
    candidates = generate_candidates(c_eq("score", 5), q_must(q_mv("score", 5)))
    records = [item.metadata for item in candidates]
    assert {"score": 5} in records
    assert {"score": 5.0} in records
    assert {"score": 4} in records
    assert {"score": 6} in records
    assert {"score": [5]} in records
    assert {"score": [6]} in records
    assert {"score": [4.0]} in records
    # No mixed-type arrays: Chroma rejects them.
    for record in records:
        value = record.get("score")
        if isinstance(value, list):
            assert len({type(item) for item in value}) == 1
            assert len(value) >= 1


def test_bool_variants_and_homogeneous_arrays():
    candidates = generate_candidates(c_eq("flag", True), q_must(q_mv("flag", True)))
    records = [item.metadata for item in candidates]
    assert {"flag": True} in records
    assert {"flag": False} in records
    assert {"flag": [True]} in records
    assert {"flag": [True, False]} in records
    assert all(
        len({type(element) for element in record["flag"]}) == 1
        for record in records
        if isinstance(record.get("flag"), list)
    )


def test_string_variants_include_literal_other_empty_and_arrays():
    candidates = generate_candidates(c_eq("color", "red"), q_must(q_mv("color", "red")))
    records = [item.metadata for item in candidates]
    assert {"color": "red"} in records
    assert {"color": ""} in records
    assert {"color": "other"} in records
    assert {"color": ["red"]} in records
    assert {"color": ["red", "other"]} in records
    assert {"color": ["other", "red"]} in records


def test_multifield_candidates_include_combined_records_and_arrays():
    source = c_or(e_atom("color", "red"), e_atom("tenant", "a"))
    destination = q_must(q_mv("color", "red"), q_mv("tenant", "a"))
    candidates = generate_candidates(source, destination)
    records = [item.metadata for item in candidates]
    assert {"color": "red"} in records
    assert {"tenant": "a"} in records
    assert {"color": "red", "tenant": "a"} in records
    assert {"color": ["red"], "tenant": "a"} in records
    assert {"color": "red", "tenant": ["a"]} in records
    assert len(records) < 600


def test_range_candidates_include_array_elements_and_boundaries():
    records = [
        item.metadata
        for item in generate_candidates(c_gt("score", 5), q_must({"key": "score", "range": {"gt": 5}}))
    ]
    assert {"score": 5} in records
    assert {"score": 6} in records
    assert {"score": [6]} in records
    assert {"score": [4]} in records
    assert {"score": 5.0} in records


def test_candidate_cap_is_applied_after_minimality_sort():
    candidates = generate_candidates(
        c_in("color", ["red", "blue", "green", "atlas", "backup", "support", "AUTH4017"]),
        q_must(q_mv("tenant", "a")),
        max_candidates=5,
    )
    assert len(candidates) == 5
    assert [item.index for item in candidates] == [0, 1, 2, 3, 4]
    assert [item.metadata for item in candidates][:1] == [{}]
    costs = [item.cost for item in candidates]
    assert costs == sorted(costs)


def test_invalid_filters_and_bad_max_candidates_raise():
    with pytest.raises(FilterFormatError):
        generate_candidates({"color": {"$bogus": 1}}, None)
    with pytest.raises(ValueError):
        generate_candidates(None, None, max_candidates=0)
