"""Structural validation and literal scanning for native Chroma/Qdrant filters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .models import PAD_KEY, FilterFormatError

CHROMA_OPS = {
    "$eq",
    "$ne",
    "$gt",
    "$gte",
    "$lt",
    "$lte",
    "$in",
    "$nin",
    "$contains",
    "$not_contains",
}
CHROMA_RANGE_OPS = {"$gt", "$gte", "$lt", "$lte"}
CHROMA_LIST_OPS = {"$in", "$nin"}
QDRANT_CLAUSES = ("must", "should", "must_not")
QDRANT_RANGE_KEYS = {"gt", "gte", "lt", "lte"}


def type_tag(value: Any) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "str"
    if isinstance(value, list):
        return "array"
    raise FilterFormatError(f"unsupported literal value: {value!r}")


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _require_scalar(value: Any, context: str) -> None:
    if isinstance(value, (str, bool, int, float)):
        return
    raise FilterFormatError(f"{context} requires a scalar str/int/float/bool, got {value!r}")


def _require_homogeneous_nonempty_list(values: Any, context: str) -> None:
    if not isinstance(values, list) or not values:
        raise FilterFormatError(f"{context} requires a non-empty list, got {values!r}")
    tags = [type_tag(item) for item in values]
    if len(set(tags)) != 1:
        raise FilterFormatError(f"{context} requires a homogeneous list, got {values!r}")


def _validate_chroma_field_ops(field_name: str, ops: Any) -> None:
    if not isinstance(field_name, str) or not field_name or field_name.startswith("$"):
        raise FilterFormatError(f"invalid Chroma metadata field name: {field_name!r}")
    if field_name == PAD_KEY:
        raise FilterFormatError(f"field name {PAD_KEY!r} is reserved")
    if not isinstance(ops, dict) or len(ops) != 1:
        raise FilterFormatError(
            f"Chroma field {field_name!r} must map to one operator object, got {ops!r}"
        )
    op, operand = next(iter(ops.items()))
    if op not in CHROMA_OPS:
        raise FilterFormatError(f"unsupported Chroma operator {op!r} on {field_name!r}")
    if op in CHROMA_RANGE_OPS:
        if not is_number(operand):
            raise FilterFormatError(f"Chroma {op} on {field_name!r} requires a number, got {operand!r}")
    elif op in CHROMA_LIST_OPS:
        _require_homogeneous_nonempty_list(operand, f"Chroma {op} on {field_name!r}")
    else:
        _require_scalar(operand, f"Chroma {op} on {field_name!r}")


def validate_chroma_where(where: Any) -> None:
    """Validate the native ``where`` object Chroma's ``get`` API accepts."""

    if where is None:
        return
    if not isinstance(where, dict) or not where:
        raise FilterFormatError(f"Chroma where must be None or a non-empty object, got {where!r}")
    logical = [key for key in where if key in ("$and", "$or")]
    if logical:
        if len(where) != 1 or len(logical) != 1:
            raise FilterFormatError(f"Chroma $and/$or must be the only top-level key: {where!r}")
        op = logical[0]
        children = where[op]
        if not isinstance(children, list) or len(children) < 2:
            raise FilterFormatError(f"Chroma {op} requires a list with at least two where expressions")
        for child in children:
            validate_chroma_where(child)
        return
    for field_name, ops in where.items():
        _validate_chroma_field_ops(field_name, ops)


def _validate_qdrant_match(match: Any, key: str) -> None:
    if not isinstance(match, dict) or len(match) != 1:
        raise FilterFormatError(f"Qdrant match on {key!r} must have exactly one operator, got {match!r}")
    op, value = next(iter(match.items()))
    if op == "value":
        _require_scalar(value, f"Qdrant match.value on {key!r}")
    elif op in ("any", "except"):
        _require_homogeneous_nonempty_list(value, f"Qdrant match.{op} on {key!r}")
    elif op == "text":
        if not isinstance(value, str):
            raise FilterFormatError(f"Qdrant match.text on {key!r} requires a string")
    else:
        raise FilterFormatError(f"unsupported Qdrant match operator {op!r} on {key!r}")


def _validate_qdrant_range(value: Any, key: str) -> None:
    if not isinstance(value, dict) or not value:
        raise FilterFormatError(f"Qdrant range on {key!r} must be a non-empty object")
    unknown = set(value) - QDRANT_RANGE_KEYS
    if unknown:
        raise FilterFormatError(f"unsupported Qdrant range bounds on {key!r}: {sorted(unknown)}")
    for bound, operand in value.items():
        if not is_number(operand):
            raise FilterFormatError(f"Qdrant range {bound} on {key!r} requires a number, got {operand!r}")


def _validate_qdrant_condition(node: Any) -> None:
    if not isinstance(node, dict):
        raise FilterFormatError(f"Qdrant condition must be an object, got {node!r}")
    if "key" in node:
        keys = set(node)
        if keys not in ({"key", "match"}, {"key", "range"}):
            raise FilterFormatError(f"Qdrant field condition must have key plus match or range: {node!r}")
        key = node["key"]
        if not isinstance(key, str) or not key:
            raise FilterFormatError(f"Qdrant condition key must be a non-empty string, got {key!r}")
        if key == PAD_KEY:
            raise FilterFormatError(f"field name {PAD_KEY!r} is reserved")
        if "match" in node:
            _validate_qdrant_match(node["match"], key)
        else:
            _validate_qdrant_range(node["range"], key)
        return
    if "is_empty" in node:
        payload = node["is_empty"]
        if set(node) != {"is_empty"} or not isinstance(payload, dict) or set(payload) != {"key"}:
            raise FilterFormatError(f"Qdrant is_empty must be {{'is_empty': {{'key': ...}}}}: {node!r}")
        key = payload["key"]
        if not isinstance(key, str) or not key:
            raise FilterFormatError(f"Qdrant is_empty key must be a non-empty string, got {key!r}")
        if key == PAD_KEY:
            raise FilterFormatError(f"field name {PAD_KEY!r} is reserved")
        return
    if set(node) <= set(QDRANT_CLAUSES):
        validate_qdrant_filter(node)
        return
    raise FilterFormatError(f"unsupported Qdrant condition: {node!r}")


def validate_qdrant_filter(qfilter: Any) -> None:
    """Validate the native Qdrant filter JSON used by the REST scroll endpoint."""

    if qfilter is None:
        return
    if not isinstance(qfilter, dict):
        raise FilterFormatError(f"Qdrant filter must be None or an object, got {qfilter!r}")
    if not qfilter:
        return
    unknown = set(qfilter) - set(QDRANT_CLAUSES)
    if unknown:
        raise FilterFormatError(f"unsupported Qdrant filter clauses: {sorted(unknown)}")
    for clause in QDRANT_CLAUSES:
        if clause not in qfilter:
            continue
        conditions = qfilter[clause]
        if not isinstance(conditions, list):
            raise FilterFormatError(f"Qdrant filter {clause!r} must be a list, got {conditions!r}")
        for condition in conditions:
            if (
                isinstance(condition, dict)
                and condition
                and set(condition) <= set(QDRANT_CLAUSES)
            ):
                validate_qdrant_filter(condition)
            else:
                _validate_qdrant_condition(condition)


@dataclass
class FieldInfo:
    literals: list[tuple[str, Any]] = field(default_factory=list)
    chroma_ops: set[str] = field(default_factory=set)
    qdrant_ops: set[str] = field(default_factory=set)
    has_range: bool = False
    has_is_empty: bool = False

    def add(self, value: Any) -> None:
        tag = type_tag(value)
        if not any(tag == existing_tag and value == existing for existing_tag, existing in self.literals):
            self.literals.append((tag, value))

    def sorted_literals(self) -> list[tuple[str, Any]]:
        return sorted(self.literals, key=lambda item: (item[0], repr(item[1])))


def _walk_chroma(where: dict[str, Any] | None, fields: dict[str, FieldInfo]) -> None:
    if not where:
        return
    if "$and" in where or "$or" in where:
        op = "$and" if "$and" in where else "$or"
        for child in where[op]:
            _walk_chroma(child, fields)
        return
    for field_name, ops in where.items():
        info = fields.setdefault(field_name, FieldInfo())
        for op, operand in ops.items():
            info.chroma_ops.add(op)
            if op in CHROMA_LIST_OPS:
                for item in operand:
                    info.add(item)
            elif op in CHROMA_RANGE_OPS:
                info.has_range = True
                info.add(operand)
            else:
                info.add(operand)


def _walk_qdrant_condition(condition: dict[str, Any], fields: dict[str, FieldInfo]) -> None:
    if "key" in condition:
        key = condition["key"]
        info = fields.setdefault(key, FieldInfo())
        if "match" in condition:
            match = condition["match"]
            if "value" in match:
                info.qdrant_ops.add("match.value")
                info.add(match["value"])
            elif "any" in match:
                info.qdrant_ops.add("match.any")
                for item in match["any"]:
                    info.add(item)
            elif "except" in match:
                info.qdrant_ops.add("match.except")
                for item in match["except"]:
                    info.add(item)
            elif "text" in match:
                info.qdrant_ops.add("match.text")
                info.add(match["text"])
        if "range" in condition:
            info.qdrant_ops.add("range")
            info.has_range = True
            for bound in condition["range"].values():
                info.add(bound)
        return
    if "is_empty" in condition:
        key = condition["is_empty"]["key"]
        info = fields.setdefault(key, FieldInfo())
        info.qdrant_ops.add("is_empty")
        info.has_is_empty = True
        return
    _walk_qdrant(condition, fields)


def _walk_qdrant(qfilter: dict[str, Any] | None, fields: dict[str, FieldInfo]) -> None:
    if not qfilter:
        return
    if "key" in qfilter or "is_empty" in qfilter:
        _walk_qdrant_condition(qfilter, fields)
        return
    for clause in QDRANT_CLAUSES:
        for condition in qfilter.get(clause, []):
            if isinstance(condition, dict) and condition and set(condition) <= set(QDRANT_CLAUSES):
                _walk_qdrant(condition, fields)
            else:
                _walk_qdrant_condition(condition, fields)


def scan_filter_pair(
    source_where: dict[str, Any] | None,
    destination_filter: dict[str, Any] | None,
) -> dict[str, FieldInfo]:
    """Validate a pair and collect fields/literals referenced by either filter.

    Fields without literal operands (for example only ``is_empty``) receive a
    default string literal so the candidate domain still includes a present and
    an absent value.
    """

    validate_chroma_where(source_where)
    validate_qdrant_filter(destination_filter)
    fields: dict[str, FieldInfo] = {}
    _walk_chroma(source_where, fields)
    _walk_qdrant(destination_filter, fields)
    for info in fields.values():
        if not info.literals:
            info.add("x")
    return dict(sorted(fields.items()))
