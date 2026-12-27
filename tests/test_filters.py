from __future__ import annotations

import pytest

from filter_witness.filters import (
    FilterFormatError,
    scan_filter_pair,
    validate_chroma_where,
    validate_qdrant_filter,
)
from filter_witness.models import PAD_KEY


def test_validate_chroma_where_accepts_nested_and_field_operators():
    validate_chroma_where(None)
    validate_chroma_where(
        {
            "$and": [
                {"color": {"$eq": "red"}},
                {
                    "$or": [
                        {"color": {"$contains": "red"}},
                        {"score": {"$gte": 2}},
                    ]
                },
            ]
        }
    )
    for operator, operand in [
        ("$eq", "x"),
        ("$ne", 1),
        ("$gt", 1.5),
        ("$gte", 2),
        ("$lt", 3),
        ("$lte", 4),
        ("$in", ["red", "blue"]),
        ("$nin", [1, 2]),
        ("$contains", True),
        ("$not_contains", 3),
    ]:
        validate_chroma_where({"field": {operator: operand}})


@pytest.mark.parametrize(
    "where",
    [
        {},
        {"$and": [{"color": {"$eq": "red"}}]},
        {"$or": []},
        {"$and": [{"color": {"$eq": "red"}}, {"$bogus": {"$eq": 1}}]},
        {"color": {"$eq": "red", "$ne": "blue"}},
        {"color": {"$unknown": "red"}},
        {"color": {"$gt": "a"}},
        {"color": {"$gt": True}},
        {"color": {"$in": []}},
        {"color": {"$in": [1, "x"]}},
        {"color": {"$in": [1, 2.5]}},
        {"color": {"$eq": ["red"]}},
        {"color": {"$eq": None}},
        {PAD_KEY: {"$eq": 1}},
        {"": {"$eq": 1}},
        {"$eq": 1},
    ],
)
def test_validate_chroma_where_rejects_invalid(where):
    with pytest.raises(FilterFormatError):
        validate_chroma_where(where)


def test_validate_qdrant_filter_accepts_clauses_and_conditions():
    validate_qdrant_filter(None)
    validate_qdrant_filter({})
    validate_qdrant_filter(
        {
            "must": [
                {"key": "color", "match": {"value": "red"}},
                {"key": "color", "match": {"any": ["red", "blue"]}},
                {"key": "color", "match": {"except": ["red"]}},
                {"key": "text", "match": {"text": "red"}},
                {"key": "score", "range": {"gte": 2, "lt": 5}},
                {"is_empty": {"key": "color"}},
                {"must": [{"key": "flag", "match": {"value": True}}]},
            ],
            "should": [{"key": "tenant", "match": {"value": "a"}}],
            "must_not": [{"key": "score", "range": {"gt": 5}}],
        }
    )


@pytest.mark.parametrize(
    "qfilter",
    [
        {"unknown": []},
        {"must": {"key": "color", "match": {"value": "red"}}},
        {"must": [{"key": "color"}]},
        {"must": [{"key": "color", "match": {"value": "red"}, "range": {"gt": 1}}]},
        {"must": [{"key": "color", "match": {"value": ["red"]}}]},
        {"must": [{"key": "color", "match": {"any": []}}]},
        {"must": [{"key": "color", "match": {"any": [1, "red"]}}]},
        {"must": [{"key": "color", "match": {"text": 1}}]},
        {"must": [{"key": "score", "range": {"gt": "1"}}]},
        {"must": [{"key": "score", "range": {}}]},
        {"must": [{"key": "score", "range": {"unknown": 1}}]},
        {"must": [{"is_empty": {"key": "color"}, "extra": 1}]},
        {"must": [{"is_empty": {"key": ""}}]},
        {"must": [{"key": PAD_KEY, "match": {"value": 1}}]},
        {"must": [{"bogus": {"key": "color"}}]},
    ],
)
def test_validate_qdrant_filter_rejects_invalid(qfilter):
    with pytest.raises(FilterFormatError):
        validate_qdrant_filter(qfilter)


def test_scan_filter_pair_collects_fields_literals_and_ops():
    source = {
        "$and": [
            {"color": {"$eq": "red"}},
            {"color": {"$contains": "red"}},
            {"score": {"$gte": 2}},
            {"flag": {"$eq": True}},
        ]
    }
    destination = {
        "must": [
            {"key": "color", "match": {"value": "red"}},
            {"key": "score", "range": {"gte": 2}},
            {"is_empty": {"key": "missing"}},
        ]
    }
    fields = scan_filter_pair(source, destination)
    assert list(fields) == ["color", "flag", "missing", "score"]
    color = fields["color"]
    assert ("str", "red") in color.literals
    assert color.chroma_ops == {"$eq", "$contains"}
    assert color.qdrant_ops == {"match.value"}
    assert fields["score"].has_range is True
    assert {tag for tag, _ in fields["score"].literals} == {"int"}
    assert fields["flag"].literals == [("bool", True)]
    assert fields["missing"].has_is_empty is True
    assert fields["missing"].literals == [("str", "x")]


def test_scan_handles_range_lists_nested_and_empty_filters():
    fields = scan_filter_pair(
        {"$or": [{"tags": {"$in": ["a", "b"]}}, {"score": {"$lt": 4.5}}]},
        {"must": [{"should": [{"key": "tags", "match": {"any": ["a"]}}]}]},
    )
    assert {tag for tag, _ in fields["tags"].literals} == {"str"}
    assert [value for _, value in fields["tags"].literals] == ["a", "b"]
    assert fields["tags"].chroma_ops == {"$in"}
    assert fields["tags"].qdrant_ops == {"match.any"}
    assert fields["score"].literals == [("float", 4.5)]
    assert fields["score"].has_range is True
    assert scan_filter_pair(None, None) == {}


def test_filter_format_error_is_value_error():
    assert issubclass(FilterFormatError, ValueError)
