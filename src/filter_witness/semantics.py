"""Pure-Python reference semantics for Chroma and Qdrant metadata filters.

The live engines are the oracle for checked-in results. This module mirrors the
observed semantics of Chroma 1.5.9 and Qdrant 1.21.0 so unit tests and
candidate-tree checks can run without either engine; live validation compares
engine responses against this model.
"""

from __future__ import annotations

from typing import Any

from .filters import is_number, validate_chroma_where, validate_qdrant_filter


def chroma_equal(value: Any, operand: Any) -> bool:
    """Chroma compares bools separately, strings only with strings, and ints/floats numerically."""

    if isinstance(value, bool) or isinstance(operand, bool):
        return isinstance(value, bool) and isinstance(operand, bool) and value == operand
    if isinstance(value, (int, float)) and isinstance(operand, (int, float)):
        return value == operand
    if isinstance(value, str) and isinstance(operand, str):
        return value == operand
    return False


def _chroma_range_matches(value: Any, op: str, operand: int | float) -> bool:
    if not is_number(value):
        return False
    if op == "$gt":
        return value > operand
    if op == "$gte":
        return value >= operand
    if op == "$lt":
        return value < operand
    if op == "$lte":
        return value <= operand
    raise AssertionError(op)


def _chroma_field_matches(present: bool, value: Any, op: str, operand: Any) -> bool:
    if op == "$eq":
        return present and not isinstance(value, list) and chroma_equal(value, operand)
    if op == "$ne":
        return not (present and not isinstance(value, list) and chroma_equal(value, operand))
    if op == "$in":
        return (
            present
            and not isinstance(value, list)
            and any(chroma_equal(value, item) for item in operand)
        )
    if op == "$nin":
        return not (
            present
            and not isinstance(value, list)
            and any(chroma_equal(value, item) for item in operand)
        )
    if op in ("$gt", "$gte", "$lt", "$lte"):
        return present and _chroma_range_matches(value, op, operand)
    if op == "$contains":
        return (
            present
            and isinstance(value, list)
            and any(chroma_equal(item, operand) for item in value)
        )
    if op == "$not_contains":
        return not (
            present
            and isinstance(value, list)
            and any(chroma_equal(item, operand) for item in value)
        )
    raise AssertionError(op)


def chroma_matches(where: dict[str, Any] | None, metadata: dict[str, Any]) -> bool:
    if where is None:
        return True
    validate_chroma_where(where)
    if "$and" in where:
        return all(chroma_matches(child, metadata) for child in where["$and"])
    if "$or" in where:
        return any(chroma_matches(child, metadata) for child in where["$or"])
    for field_name, ops in where.items():
        op, operand = next(iter(ops.items()))
        present = field_name in metadata
        value = metadata.get(field_name)
        if not _chroma_field_matches(present, value, op, operand):
            return False
    return True


def qdrant_strict_equal(value: Any, operand: Any) -> bool:
    """Qdrant match values distinguish bool/int/float/str and compare arrays element-wise."""

    if isinstance(value, bool) or isinstance(operand, bool):
        return isinstance(value, bool) and isinstance(operand, bool) and value == operand
    return type(value) is type(operand) and value == operand


def _qdrant_elements(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [value]


def _qdrant_range_matches(value: Any, bounds: dict[str, int | float]) -> bool:
    for element in _qdrant_elements(value):
        if not is_number(element):
            continue
        ok = True
        for bound, operand in bounds.items():
            if bound == "gt" and not element > operand:
                ok = False
            elif bound == "gte" and not element >= operand:
                ok = False
            elif bound == "lt" and not element < operand:
                ok = False
            elif bound == "lte" and not element <= operand:
                ok = False
            if not ok:
                break
        if ok:
            return True
    return False


def _qdrant_condition_matches(condition: dict[str, Any], metadata: dict[str, Any]) -> bool:
    if "key" in condition:
        key = condition["key"]
        if key not in metadata:
            return False
        value = metadata[key]
        if "match" in condition:
            match = condition["match"]
            elements = _qdrant_elements(value)
            if "value" in match:
                return any(qdrant_strict_equal(el, match["value"]) for el in elements)
            if "any" in match:
                allowed = match["any"]
                return any(
                    qdrant_strict_equal(el, option) for el in elements for option in allowed
                )
            if "except" in match:
                excluded = match["except"]
                return any(
                    not any(qdrant_strict_equal(el, option) for option in excluded)
                    for el in elements
                )
            if "text" in match:
                raise NotImplementedError("reference model does not implement Qdrant match.text")
        if "range" in condition:
            return _qdrant_range_matches(value, condition["range"])
        raise AssertionError(f"unexpected field condition: {condition!r}")
    if "is_empty" in condition:
        key = condition["is_empty"]["key"]
        if key not in metadata:
            return True
        value = metadata[key]
        return value is None or value == []
    return qdrant_matches(condition, metadata)


def qdrant_matches(qfilter: dict[str, Any] | None, metadata: dict[str, Any]) -> bool:
    if qfilter is None:
        return True
    validate_qdrant_filter(qfilter)
    if "key" in qfilter or "is_empty" in qfilter:
        return _qdrant_condition_matches(qfilter, metadata)
    must = qfilter.get("must") or []
    must_not = qfilter.get("must_not") or []
    should = qfilter.get("should") or []
    if not all(_qdrant_condition_matches(condition, metadata) for condition in must):
        return False
    if any(_qdrant_condition_matches(condition, metadata) for condition in must_not):
        return False
    return not should or any(_qdrant_condition_matches(condition, metadata) for condition in should)
