from __future__ import annotations

from filter_witness.engines import ReferenceChromaEngine, ReferenceQdrantEngine
from filter_witness.semantics import chroma_matches, qdrant_matches


def test_chroma_eq_is_scalar_only_and_numeric_across_int_float():
    where = {"color": {"$eq": "red"}}
    assert chroma_matches(where, {"color": "red"}) is True
    assert chroma_matches(where, {"color": ["red"]}) is False
    assert chroma_matches(where, {"color": ["red", "blue"]}) is False
    assert chroma_matches(where, {}) is False
    assert chroma_matches({"score": {"$eq": 5}}, {"score": 5}) is True
    assert chroma_matches({"score": {"$eq": 5}}, {"score": 5.0}) is True
    assert chroma_matches({"flag": {"$eq": True}}, {"flag": True}) is True
    assert chroma_matches({"flag": {"$eq": True}}, {"flag": 1}) is False
    assert chroma_matches({"score": {"$eq": 1}}, {"score": True}) is False


def test_chroma_ne_in_nin_and_contains_complements_include_missing():
    assert chroma_matches({"color": {"$ne": "red"}}, {"color": "blue"}) is True
    assert chroma_matches({"color": {"$ne": "red"}}, {"color": "red"}) is False
    assert chroma_matches({"color": {"$ne": "red"}}, {}) is True
    assert chroma_matches({"color": {"$ne": "red"}}, {"color": ["red"]}) is True
    assert chroma_matches({"color": {"$in": ["red", "blue"]}}, {"color": "blue"}) is True
    assert chroma_matches({"color": {"$in": ["red", "blue"]}}, {"color": ["blue"]}) is False
    assert chroma_matches({"color": {"$nin": ["red", "blue"]}}, {}) is True
    assert chroma_matches({"color": {"$nin": ["red"]}}, {"color": ["red", "blue"]}) is True
    assert chroma_matches({"color": {"$contains": "red"}}, {"color": ["red", "blue"]}) is True
    assert chroma_matches({"color": {"$contains": "red"}}, {"color": "red"}) is False
    assert chroma_matches({"color": {"$contains": "red"}}, {}) is False
    assert chroma_matches({"color": {"$not_contains": "red"}}, {"color": "red"}) is True
    assert chroma_matches({"color": {"$not_contains": "red"}}, {"color": ["red", "blue"]}) is False
    assert chroma_matches({"color": {"$not_contains": "red"}}, {}) is True


def test_chroma_ranges_ignore_arrays_strings_missing_and_bool():
    where = {"score": {"$gt": 5}}
    assert chroma_matches(where, {"score": 6}) is True
    assert chroma_matches(where, {"score": 6.0}) is True
    assert chroma_matches(where, {"score": 5}) is False
    assert chroma_matches(where, {"score": [6]}) is False
    assert chroma_matches(where, {"score": "6"}) is False
    assert chroma_matches(where, {"score": True}) is False
    assert chroma_matches(where, {}) is False
    assert chroma_matches({"score": {"$gte": 5}}, {"score": 5.0}) is True
    assert chroma_matches({"score": {"$lt": 5}}, {"score": 4.5}) is True
    assert chroma_matches({"score": {"$lte": 5}}, {"score": 5}) is True


def test_chroma_boolean_and_or():
    where = {
        "$and": [
            {"$or": [{"color": {"$eq": "red"}}, {"color": {"$eq": "blue"}}]},
            {"color": {"$ne": "blue"}},
        ]
    }
    assert chroma_matches(where, {"color": "red"}) is True
    assert chroma_matches(where, {"color": "blue"}) is False
    assert chroma_matches(where, {"color": "green"}) is False
    assert chroma_matches(where, {}) is False


def test_qdrant_match_value_scalar_and_array_element_strict_types():
    condition = {"must": [{"key": "color", "match": {"value": "red"}}]}
    assert qdrant_matches(condition, {"color": "red"}) is True
    assert qdrant_matches(condition, {"color": ["red"]}) is True
    assert qdrant_matches(condition, {"color": ["blue", "red"]}) is True
    assert qdrant_matches(condition, {"color": "blue"}) is False
    assert qdrant_matches(condition, {}) is False
    assert qdrant_matches({"must": [{"key": "score", "match": {"value": 5}}]}, {"score": 5}) is True
    assert qdrant_matches({"must": [{"key": "score", "match": {"value": 5}}]}, {"score": 5.0}) is False
    assert qdrant_matches({"must": [{"key": "flag", "match": {"value": True}}]}, {"flag": [True]}) is True
    assert qdrant_matches({"must": [{"key": "flag", "match": {"value": True}}]}, {"flag": 1}) is False


def test_qdrant_match_any_and_except_semantics():
    any_red = {"must": [{"key": "color", "match": {"any": ["red"]}}]}
    assert qdrant_matches(any_red, {"color": "red"}) is True
    assert qdrant_matches(any_red, {"color": ["blue", "red"]}) is True
    assert qdrant_matches(any_red, {"color": "blue"}) is False
    assert qdrant_matches(any_red, {}) is False

    except_red = {"must": [{"key": "color", "match": {"except": ["red"]}}]}
    assert qdrant_matches(except_red, {"color": "blue"}) is True
    assert qdrant_matches(except_red, {"color": "red"}) is False
    assert qdrant_matches(except_red, {"color": ["red", "blue"]}) is True
    assert qdrant_matches(except_red, {"color": ["red"]}) is False
    assert qdrant_matches(except_red, {"color": []}) is False
    assert qdrant_matches(except_red, {}) is False
    assert qdrant_matches(except_red, {"color": 5}) is True


def test_qdrant_range_matches_array_elements_and_numeric_cross_type():
    condition = {"must": [{"key": "score", "range": {"gt": 2, "lte": 5}}]}
    assert qdrant_matches(condition, {"score": 3}) is True
    assert qdrant_matches(condition, {"score": 3.0}) is True
    assert qdrant_matches(condition, {"score": 5}) is True
    assert qdrant_matches(condition, {"score": 2}) is False
    assert qdrant_matches(condition, {"score": [1, 4]}) is True
    assert qdrant_matches(condition, {"score": [1, 6]}) is False
    assert qdrant_matches(condition, {"score": ["3"]}) is False
    assert qdrant_matches(condition, {"score": True}) is False
    assert qdrant_matches(condition, {}) is False


def test_qdrant_is_empty_and_boolean_filters():
    assert qdrant_matches({"must": [{"is_empty": {"key": "color"}}]}, {}) is True
    assert qdrant_matches({"must": [{"is_empty": {"key": "color"}}]}, {"color": []}) is True
    assert qdrant_matches({"must": [{"is_empty": {"key": "color"}}]}, {"color": "x"}) is False
    must_not = {"must_not": [{"key": "color", "match": {"value": "red"}}]}
    assert qdrant_matches(must_not, {}) is True
    assert qdrant_matches(must_not, {"color": ["red"]}) is False
    should = {
        "should": [
            {"key": "color", "match": {"value": "red"}},
            {"key": "tenant", "match": {"value": "a"}},
        ]
    }
    assert qdrant_matches(should, {"color": "red"}) is True
    assert qdrant_matches(should, {"color": "blue"}) is False
    tautology = {
        "should": [
            {"key": "color", "match": {"value": "red"}},
            {"must_not": [{"key": "color", "match": {"value": "red"}}]},
        ]
    }
    assert qdrant_matches(tautology, {}) is True
    assert qdrant_matches(tautology, {"color": ["red"]}) is True
    assert qdrant_matches({"must": [{"should": [{"key": "color", "match": {"value": "red"}}]}]}, {"color": ["red"]}) is True
    assert qdrant_matches({"must": [{"must": [{"key": "color", "match": {"value": "blue"}}]}]}, {"color": "blue"}) is True
    assert qdrant_matches({}, {}) is True
    assert qdrant_matches(None, {}) is True


def test_reference_engines_use_model():
    metadatas = [{}, {"color": "red"}, {"color": ["red"]}, {"color": "blue"}]
    assert ReferenceChromaEngine().eligible(metadatas, {"color": {"$eq": "red"}}) == {1}
    assert ReferenceQdrantEngine().eligible(
        metadatas, {"must": [{"key": "color", "match": {"value": "red"}}]}
    ) == {1, 2}
