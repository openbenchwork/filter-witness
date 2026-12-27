"""Deterministic, minimal-first metadata candidate generation."""

from __future__ import annotations

import itertools
from typing import Any

from .filters import FieldInfo, scan_filter_pair
from .models import PAD_KEY, Candidate, canonical_json

MISSING = object()


def _primitive_key(value: Any) -> tuple[str, Any]:
    if isinstance(value, bool):
        return ("bool", value)
    if isinstance(value, int):
        return ("int", value)
    if isinstance(value, float):
        return ("float", value)
    if isinstance(value, str):
        return ("str", value)
    raise TypeError(f"unsupported metadata value: {value!r}")


def _value_key(value: Any) -> tuple[Any, ...]:
    if value is MISSING:
        return ("missing",)
    if isinstance(value, list):
        return ("array", tuple(_primitive_key(item) for item in value))
    return ("scalar", _primitive_key(value))


def _variant_sort_key(value: Any) -> tuple[int, int, int, int, str]:
    if value is MISSING:
        return (0, 0, 0, 0, "")
    text = canonical_json(value)
    if isinstance(value, list):
        return (2, len(value), len(text), 0, text)
    return (1, 0, len(text), 0, text)


def _field_variants(info: FieldInfo) -> list[Any]:
    strings: list[str] = []
    ints: list[int] = []
    floats: list[float] = []
    bools: list[bool] = []
    for tag, value in info.sorted_literals():
        if tag == "str":
            strings.append(value)
        elif tag == "int":
            ints.append(value)
        elif tag == "float":
            floats.append(value)
        elif tag == "bool":
            bools.append(value)

    values: list[Any] = [MISSING]
    seen: set[tuple[Any, ...]] = {_value_key(MISSING)}

    def add(value: Any) -> None:
        key = _value_key(value)
        if key not in seen:
            seen.add(key)
            values.append(value)

    for value in strings:
        add(value)
    if strings:
        if "" not in strings:
            add("")
        other = "other"
        while other in strings:
            other += "_"
        add(other)
    for value in ints:
        add(value)
        add(value - 1)
        add(value + 1)
        add(float(value))
    for value in floats:
        add(value)
        add(value - 1.0)
        add(value + 1.0)
        if value.is_integer():
            add(int(value))
    if bools:
        add(True)
        add(False)

    # Homogeneous arrays only: Chroma rejects mixed-type metadata arrays.
    for value in strings:
        add([value])
    if strings:
        other = "other"
        while other in strings:
            other += "_"
        for value in strings:
            add([value, other])
            add([other, value])
        for left, right in itertools.permutations(strings, 2):
            add([left, right])
    for value in ints:
        add([value])
        add([value - 1])
        add([value + 1])
        add([value, value + 1])
        add([value - 1, value])
    for left, right in itertools.permutations(ints, 2):
        add([left, right])
    for value in floats:
        add([value])
        add([value - 1.0])
        add([value + 1.0])
        add([value, value + 1.0])
        add([value - 1.0, value])
    for left, right in itertools.permutations(floats, 2):
        add([left, right])
    if bools:
        add([True])
        add([False])
        add([True, False])
        add([False, True])

    return sorted(values, key=_variant_sort_key)


def _record_cost(record: dict[str, Any]) -> tuple[int, int, int, int, str]:
    present_fields = len(record)
    total_values = sum(len(value) if isinstance(value, list) else 1 for value in record.values())
    array_fields = sum(1 for value in record.values() if isinstance(value, list))
    text = canonical_json(record)
    return (present_fields, total_values, array_fields, len(text), text)


def _combo_variants(variants: list[Any]) -> list[Any]:
    missing = [value for value in variants if value is MISSING]
    scalars = [value for value in variants if value is not MISSING and not isinstance(value, list)]
    arrays = [value for value in variants if isinstance(value, list)]
    selected = missing + scalars[:5] + arrays[:3]
    return sorted(selected, key=_variant_sort_key)


def generate_candidates(
    source_where: dict[str, Any] | None,
    destination_filter: dict[str, Any] | None,
    *,
    max_candidates: int = 600,
) -> list[Candidate]:
    """Generate Chroma-valid metadata records ordered by minimality.

    The domain covers every field referenced by either filter, with missing
    fields, literal scalars, cross-type/neighbouring scalars, and non-empty
    homogeneous arrays. Candidate records are sorted by a cost tuple
    ``(present_fields, total_values, array_fields, json_length, json)`` so the
    first distinguishing record is a minimal witness.
    """

    if max_candidates < 1:
        raise ValueError("max_candidates must be at least 1")
    fields = scan_filter_pair(source_where, destination_filter)
    field_names = list(fields)
    variants = {name: _field_variants(fields[name]) for name in field_names}

    records: list[dict[str, Any]] = [{}]
    for name in field_names:
        for value in variants[name]:
            if value is MISSING:
                continue
            records.append({name: value})

    if len(field_names) >= 2:
        combos = [_combo_variants(variants[name]) for name in field_names]
        for combination in itertools.product(*combos):
            if all(value is MISSING for value in combination):
                continue
            record = {
                name: value
                for name, value in zip(field_names, combination)
                if value is not MISSING
            }
            records.append(record)

    dedup: dict[str, dict[str, Any]] = {}
    for record in records:
        dedup.setdefault(canonical_json(record), record)
    ordered = sorted(dedup.values(), key=_record_cost)[:max_candidates]

    candidates: list[Candidate] = []
    for index, record in enumerate(ordered):
        engine_metadata = dict(record) if record else {PAD_KEY: "1"}
        candidates.append(
            Candidate(
                index=index,
                metadata=dict(record),
                engine_metadata=engine_metadata,
                cost=_record_cost(record),
            )
        )
    return candidates
