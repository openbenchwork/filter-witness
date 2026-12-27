"""Built-in corpus: 30 deliberately wrong translations and 30 equivalent controls."""

from __future__ import annotations

from typing import Any

from .models import FilterPair


def c_eq(field: str, value: Any) -> dict[str, Any]:
    return {field: {"$eq": value}}


def c_ne(field: str, value: Any) -> dict[str, Any]:
    return {field: {"$ne": value}}


def c_gt(field: str, value: Any) -> dict[str, Any]:
    return {field: {"$gt": value}}


def c_gte(field: str, value: Any) -> dict[str, Any]:
    return {field: {"$gte": value}}


def c_lt(field: str, value: Any) -> dict[str, Any]:
    return {field: {"$lt": value}}


def c_lte(field: str, value: Any) -> dict[str, Any]:
    return {field: {"$lte": value}}


def c_in(field: str, values: list[Any]) -> dict[str, Any]:
    return {field: {"$in": list(values)}}


def c_nin(field: str, values: list[Any]) -> dict[str, Any]:
    return {field: {"$nin": list(values)}}


def c_contains(field: str, value: Any) -> dict[str, Any]:
    return {field: {"$contains": value}}


def c_not_contains(field: str, value: Any) -> dict[str, Any]:
    return {field: {"$not_contains": value}}


def c_and(*terms: dict[str, Any]) -> dict[str, Any]:
    return {"$and": [dict(term) for term in terms]}


def c_or(*terms: dict[str, Any]) -> dict[str, Any]:
    return {"$or": [dict(term) for term in terms]}


def e_atom(field: str, value: Any) -> dict[str, Any]:
    """Chroma expression matching Qdrant MatchValue(value) for strings/bools.

    Chroma ``$eq`` only matches scalar values while ``$contains`` matches array
    membership, so their disjunction has the same eligibility as Qdrant's
    element-wise ``match.value``.
    """

    return c_or(c_eq(field, value), c_contains(field, value))


def n_atom(field: str, value: Any) -> dict[str, Any]:
    """Complement of :func:`e_atom` (De Morgan of ``$ne`` and ``$not_contains``)."""

    return c_and(c_ne(field, value), c_not_contains(field, value))


def q_mv(field: str, value: Any) -> dict[str, Any]:
    return {"key": field, "match": {"value": value}}


def q_any(field: str, values: list[Any]) -> dict[str, Any]:
    return {"key": field, "match": {"any": list(values)}}


def q_except(field: str, values: list[Any]) -> dict[str, Any]:
    return {"key": field, "match": {"except": list(values)}}


def q_range(field: str, **bounds: Any) -> dict[str, Any]:
    return {"key": field, "range": dict(bounds)}


def q_is_empty(field: str) -> dict[str, Any]:
    return {"is_empty": {"key": field}}


def q_filter(
    *,
    must: list[dict[str, Any]] | None = None,
    should: list[dict[str, Any]] | None = None,
    must_not: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if must is not None:
        result["must"] = list(must)
    if should is not None:
        result["should"] = list(should)
    if must_not is not None:
        result["must_not"] = list(must_not)
    return result


def q_must(*conditions: dict[str, Any]) -> dict[str, Any]:
    return q_filter(must=list(conditions))


def q_should(*conditions: dict[str, Any]) -> dict[str, Any]:
    return q_filter(should=list(conditions))


def q_must_not(*conditions: dict[str, Any]) -> dict[str, Any]:
    return q_filter(must_not=list(conditions))


def build_incorrect() -> list[FilterPair]:
    pairs = [
        FilterPair(
            "inc-01-eq-array",
            "incorrect",
            "Chroma $eq translated as Qdrant match.value (differs on array metadata)",
            c_eq("color", "red"),
            q_must(q_mv("color", "red")),
            tags=("equality", "array"),
            expected="different",
        ),
        FilterPair(
            "inc-02-in-array",
            "incorrect",
            "Chroma $in translated as Qdrant match.any (differs on array metadata)",
            c_in("color", ["red", "blue"]),
            q_must(q_any("color", ["red", "blue"])),
            tags=("in", "array"),
            expected="different",
        ),
        FilterPair(
            "inc-03-contains-as-match-value",
            "incorrect",
            "Chroma $contains translated as Qdrant match.value (Qdrant also matches scalar)",
            c_contains("color", "red"),
            q_must(q_mv("color", "red")),
            tags=("contains", "scalar"),
            expected="different",
        ),
        FilterPair(
            "inc-04-not-contains-as-not-value",
            "incorrect",
            "Chroma $not_contains translated as must_not match.value (differs on scalar)",
            c_not_contains("color", "red"),
            q_must_not(q_mv("color", "red")),
            tags=("not_contains", "scalar"),
            expected="different",
        ),
        FilterPair(
            "inc-05-not-contains-as-match-except",
            "incorrect",
            "Chroma $not_contains translated as Qdrant match.except (arrays, scalar, missing)",
            c_not_contains("color", "red"),
            q_must(q_except("color", ["red"])),
            tags=("not_contains", "array", "missing", "documented"),
            expected="different",
            provenance="Proposal motivating semantics: Chroma $not_contains vs Qdrant match.except",
        ),
        FilterPair(
            "inc-06-not-contains-as-not-any",
            "incorrect",
            "Chroma $not_contains translated as must_not match.any (differs on scalar)",
            c_not_contains("color", "red"),
            q_must_not(q_any("color", ["red"])),
            tags=("not_contains", "scalar"),
            expected="different",
        ),
        FilterPair(
            "inc-07-ne-as-match-except",
            "incorrect",
            "Chroma $ne translated as Qdrant match.except (missing fields and arrays)",
            c_ne("color", "red"),
            q_must(q_except("color", ["red"])),
            tags=("ne", "array", "missing"),
            expected="different",
        ),
        FilterPair(
            "inc-08-ne-as-not-value",
            "incorrect",
            "Chroma $ne translated as must_not match.value (differs on arrays)",
            c_ne("color", "red"),
            q_must_not(q_mv("color", "red")),
            tags=("ne", "array"),
            expected="different",
        ),
        FilterPair(
            "inc-09-nin-as-match-except",
            "incorrect",
            "Chroma $nin translated as Qdrant match.except (missing fields and arrays)",
            c_nin("color", ["red", "blue"]),
            q_must(q_except("color", ["red", "blue"])),
            tags=("nin", "array", "missing"),
            expected="different",
        ),
        FilterPair(
            "inc-10-nin-as-not-any",
            "incorrect",
            "Chroma $nin translated as must_not match.any (differs on arrays)",
            c_nin("color", ["red", "blue"]),
            q_must_not(q_any("color", ["red", "blue"])),
            tags=("nin", "array"),
            expected="different",
        ),
        FilterPair(
            "inc-11-in-as-single-value",
            "incorrect",
            "Chroma $in [red, blue] translated as match.value red (drops blue)",
            c_in("color", ["red", "blue"]),
            q_must(q_mv("color", "red")),
            tags=("in", "scalar"),
            expected="different",
        ),
        FilterPair(
            "inc-12-eq-int-as-match-value",
            "incorrect",
            "Chroma $eq 5 translated as Qdrant match.value 5 (int/float equality differs)",
            c_eq("score", 5),
            q_must(q_mv("score", 5)),
            tags=("equality", "numeric"),
            expected="different",
        ),
        FilterPair(
            "inc-13-in-int-as-match-any",
            "incorrect",
            "Chroma $in [5] translated as Qdrant match.any [5] (numeric type and arrays)",
            c_in("score", [5]),
            q_must(q_any("score", [5])),
            tags=("in", "numeric"),
            expected="different",
        ),
        FilterPair(
            "inc-14-bool-eq-as-int-match-value",
            "incorrect",
            "Chroma $eq true translated as Qdrant match.value 1 (bool vs int)",
            c_eq("flag", True),
            q_must(q_mv("flag", 1)),
            tags=("equality", "bool"),
            expected="different",
        ),
        FilterPair(
            "inc-15-bool-eq-array",
            "incorrect",
            "Chroma $eq true translated as Qdrant match.value true (differs on bool arrays)",
            c_eq("flag", True),
            q_must(q_mv("flag", True)),
            tags=("equality", "array", "bool"),
            expected="different",
        ),
        FilterPair(
            "inc-16-gt-array",
            "incorrect",
            "Chroma $gt 5 translated as Qdrant range gt=5 (differs on numeric arrays)",
            c_gt("score", 5),
            q_must(q_range("score", gt=5)),
            tags=("range", "array"),
            expected="different",
        ),
        FilterPair(
            "inc-17-lt-array",
            "incorrect",
            "Chroma $lt 5 translated as Qdrant range lt=5 (differs on numeric arrays)",
            c_lt("score", 5),
            q_must(q_range("score", lt=5)),
            tags=("range", "array"),
            expected="different",
        ),
        FilterPair(
            "inc-18-gte-as-gt",
            "incorrect",
            "Chroma $gte 5 translated as Qdrant range gt=5 (boundary off-by-one)",
            c_gte("score", 5),
            q_must(q_range("score", gt=5)),
            tags=("range", "boundary"),
            expected="different",
        ),
        FilterPair(
            "inc-19-lte-as-lt",
            "incorrect",
            "Chroma $lte 5 translated as Qdrant range lt=5 (boundary off-by-one)",
            c_lte("score", 5),
            q_must(q_range("score", lt=5)),
            tags=("range", "boundary"),
            expected="different",
        ),
        FilterPair(
            "inc-20-gt-as-gte",
            "incorrect",
            "Chroma $gt 5 translated as Qdrant range gte=5 (boundary off-by-one)",
            c_gt("score", 5),
            q_must(q_range("score", gte=5)),
            tags=("range", "boundary"),
            expected="different",
        ),
        FilterPair(
            "inc-21-lt-as-lte",
            "incorrect",
            "Chroma $lt 5 translated as Qdrant range lte=5 (boundary off-by-one)",
            c_lt("score", 5),
            q_must(q_range("score", lte=5)),
            tags=("range", "boundary"),
            expected="different",
        ),
        FilterPair(
            "inc-22-gt-as-not-lte-missing",
            "incorrect",
            "Chroma $gt 5 translated as must_not range lte=5 (includes missing fields)",
            c_gt("score", 5),
            q_must_not(q_range("score", lte=5)),
            tags=("range", "missing"),
            expected="different",
        ),
        FilterPair(
            "inc-23-range-bounded-array",
            "incorrect",
            "Bounded Chroma range translated as Qdrant range (differs on arrays)",
            c_and(c_gte("score", 2), c_lte("score", 5)),
            q_must(q_range("score", gte=2, lte=5)),
            tags=("range", "array", "boundary"),
            expected="different",
        ),
        FilterPair(
            "inc-24-gt-threshold-shift",
            "incorrect",
            "Chroma $gt 5 translated as Qdrant range gt=6 (wrong threshold)",
            c_gt("score", 5),
            q_must(q_range("score", gt=6)),
            tags=("range", "threshold"),
            expected="different",
        ),
        FilterPair(
            "inc-25-bool-and-as-or",
            "incorrect",
            "Boolean AND of equivalent atoms translated as Qdrant should (OR)",
            c_and(e_atom("color", "red"), e_atom("color", "blue")),
            q_should(q_mv("color", "red"), q_mv("color", "blue")),
            tags=("boolean", "and-or"),
            expected="different",
        ),
        FilterPair(
            "inc-26-bool-or-as-and",
            "incorrect",
            "Boolean OR of equivalent atoms translated as Qdrant must (AND)",
            c_or(e_atom("color", "red"), e_atom("color", "blue")),
            q_must(q_mv("color", "red"), q_mv("color", "blue")),
            tags=("boolean", "and-or"),
            expected="different",
        ),
        FilterPair(
            "inc-27-range-and-as-or",
            "incorrect",
            "Chroma range AND (2 < score < 5) translated as Qdrant should (OR)",
            c_and(c_gt("score", 2), c_lt("score", 5)),
            q_should(q_range("score", gt=2), q_range("score", lt=5)),
            tags=("boolean", "range"),
            expected="different",
        ),
        FilterPair(
            "inc-28-range-or-as-and",
            "incorrect",
            "Chroma range OR translated as Qdrant must (AND)",
            c_or(c_lt("score", 2), c_gt("score", 5)),
            q_must(q_range("score", lt=2), q_range("score", gt=5)),
            tags=("boolean", "range"),
            expected="different",
        ),
        FilterPair(
            "inc-29-multifield-dropped-condition",
            "incorrect",
            "Multi-field AND drops the second condition in Qdrant translation",
            c_and(e_atom("color", "red"), e_atom("product", "support")),
            q_must(q_mv("color", "red")),
            tags=("boolean", "multi-field", "missing"),
            expected="different",
        ),
        FilterPair(
            "inc-30-multifield-precedence",
            "incorrect",
            "A AND (Bx OR By) translated as (A AND Bx) OR By in Qdrant",
            c_and(e_atom("a", "red"), c_or(e_atom("b", "x"), e_atom("b", "y"))),
            q_should(q_must(q_mv("a", "red"), q_mv("b", "x")), q_mv("b", "y")),
            tags=("boolean", "multi-field", "precedence"),
            expected="different",
        ),
    ]
    return pairs


def build_controls() -> list[FilterPair]:
    pairs: list[FilterPair] = []

    def add(
        pair_id: str,
        title: str,
        source: dict[str, Any],
        destination: dict[str, Any],
        tags: tuple[str, ...],
    ) -> None:
        pairs.append(
            FilterPair(
                pair_id,
                "control",
                title,
                source,
                destination,
                tags=tags,
                expected="equivalent",
            )
        )

    for pair_id, value in [
        ("ctl-01-eq-red-identity", "red"),
        ("ctl-02-eq-blue-identity", "blue"),
        ("ctl-03-eq-green-identity", "green"),
        ("ctl-04-eq-atlas-identity", "atlas"),
        ("ctl-05-eq-backup-identity", "backup"),
        ("ctl-06-eq-auth-identity", "AUTH4017"),
    ]:
        add(
            pair_id,
            f"Chroma $eq/$contains OR for {value!r} equals Qdrant match.value",
            e_atom("color", value),
            q_must(q_mv("color", value)),
            ("equality", "array"),
        )
    add(
        "ctl-07-eq-bool-true-identity",
        "Chroma $eq/$contains OR for true equals Qdrant match.value true",
        e_atom("flag", True),
        q_must(q_mv("flag", True)),
        ("equality", "bool", "array"),
    )
    add(
        "ctl-08-eq-bool-false-identity",
        "Chroma $eq/$contains OR for false equals Qdrant match.value false",
        e_atom("flag", False),
        q_must(q_mv("flag", False)),
        ("equality", "bool", "array"),
    )
    add(
        "ctl-09-eq-product-atlas-identity",
        "Chroma $eq/$contains OR on product equals Qdrant match.value atlas",
        e_atom("product", "atlas"),
        q_must(q_mv("product", "atlas")),
        ("equality", "array"),
    )

    for pair_id, value in [
        ("ctl-10-ne-red-identity", "red"),
        ("ctl-11-ne-blue-identity", "blue"),
        ("ctl-12-ne-green-identity", "green"),
        ("ctl-13-ne-atlas-identity", "atlas"),
        ("ctl-14-ne-backup-identity", "backup"),
    ]:
        add(
            pair_id,
            f"Chroma $ne AND $not_contains complement for {value!r} equals must_not match.value",
            n_atom("color", value),
            q_must_not(q_mv("color", value)),
            ("negation", "missing", "array"),
        )
    add(
        "ctl-15-ne-bool-true-identity",
        "Chroma complement for true equals must_not match.value true",
        n_atom("flag", True),
        q_must_not(q_mv("flag", True)),
        ("negation", "bool", "missing", "array"),
    )

    for pair_id, values, title in [
        ("ctl-16-or-red-blue-should", ["red", "blue"], "OR identity red/blue via Qdrant should"),
        ("ctl-17-or-green-atlas-should", ["green", "atlas"], "OR identity green/atlas via Qdrant should"),
        ("ctl-18-or-bool-should", [True, False], "OR identity true/false via Qdrant should"),
    ]:
        field = "flag" if isinstance(values[0], bool) else "color"
        add(
            pair_id,
            title,
            c_or(*(e_atom(field, value) for value in values)),
            q_should(*(q_mv(field, value) for value in values)),
            ("boolean", "or", "array"),
        )
    for pair_id, values in [
        ("ctl-19-or-red-blue-any", ["red", "blue"]),
        ("ctl-20-or-backup-support-any", ["backup", "support"]),
    ]:
        add(
            pair_id,
            f"OR identity {values} via Qdrant match.any",
            c_or(*(e_atom("color", value) for value in values)),
            q_must(q_any("color", values)),
            ("boolean", "or", "array"),
        )
    for pair_id, values in [
        ("ctl-21-nor-red-blue", ["red", "blue"]),
        ("ctl-22-nor-green-atlas", ["green", "atlas"]),
        ("ctl-23-nor-red-green", ["red", "green"]),
    ]:
        add(
            pair_id,
            f"Complement of OR for {values} equals must_not match.any",
            c_and(*(n_atom("color", value) for value in values)),
            q_must_not(q_any("color", values)),
            ("boolean", "negation", "missing", "array"),
        )
    add(
        "ctl-24-double-neg-red-identity",
        "Qdrant double must_not match.value red equals Chroma identity",
        e_atom("color", "red"),
        q_must_not(q_must_not(q_mv("color", "red"))),
        ("negation", "nested", "array"),
    )
    add(
        "ctl-25-double-neg-blue-identity",
        "Qdrant double must_not match.value blue equals Chroma identity",
        e_atom("color", "blue"),
        q_must_not(q_must_not(q_mv("color", "blue"))),
        ("negation", "nested", "array"),
    )
    add(
        "ctl-26-nested-must-blue-identity",
        "Nested Qdrant must filter equals Chroma identity blue",
        e_atom("color", "blue"),
        q_must(q_must(q_mv("color", "blue"))),
        ("nested", "array"),
    )
    add(
        "ctl-27-multifield-and-identity",
        "Multi-field AND identity across Chroma and Qdrant",
        c_and(e_atom("color", "red"), e_atom("tenant", "a")),
        q_must(q_mv("color", "red"), q_mv("tenant", "a")),
        ("boolean", "multi-field", "array"),
    )
    add(
        "ctl-28-multifield-reordered-identity",
        "Reordered multi-field AND identity across Chroma and Qdrant",
        c_and(e_atom("tenant", "a"), e_atom("color", "red")),
        q_must(q_mv("color", "red"), q_mv("tenant", "a")),
        ("boolean", "multi-field", "array"),
    )
    add(
        "ctl-29-range-contradiction",
        "Range contradiction matches nothing in both engines",
        c_and(c_gt("score", 5), c_lte("score", 5)),
        q_filter(must=[q_range("score", gt=5)], must_not=[q_range("score", gt=5)]),
        ("range", "boolean", "contradiction"),
    )
    add(
        "ctl-30-tautology-or-complement",
        "Chroma OR of atom and complement matches all records like Qdrant tautology",
        c_or(e_atom("color", "red"), n_atom("color", "red")),
        q_should(q_mv("color", "red"), q_must_not(q_mv("color", "red"))),
        ("boolean", "tautology", "array", "missing"),
    )
    return pairs


def build_documented() -> list[FilterPair]:
    return [
        FilterPair(
            "doc-01-not-contains-match-except",
            "documented",
            "Documented Chroma $not_contains('red') vs Qdrant match.except(['red']) mismatch",
            c_not_contains("color", "red"),
            q_must(q_except("color", ["red"])),
            tags=("not_contains", "array", "missing", "documented"),
            expected="different",
            provenance=(
                "Chroma $not_contains excludes arrays containing 'red'; Qdrant match.except "
                "accepts arrays with an element outside the exclusion list and excludes missing/scalar red"
            ),
            highlights=(
                {"color": ["red", "blue"]},
                {"color": "red"},
                {},
            ),
        )
    ]


def build_incorrect_pairs() -> list[FilterPair]:
    return build_incorrect()


def build_control_pairs() -> list[FilterPair]:
    return build_controls()


def documented_pairs() -> list[FilterPair]:
    return build_documented()


def corpus_pairs() -> list[FilterPair]:
    """Return the 60 scored pairs: 30 incorrect translations plus 30 controls."""

    return [*build_incorrect(), *build_controls()]


def builtin_pairs() -> list[FilterPair]:
    """Return all built-in pairs (scored corpus plus documented example)."""

    return [*corpus_pairs(), *documented_pairs()]


def corpus_manifest() -> list[dict[str, Any]]:
    return [pair.to_dict() for pair in builtin_pairs()]
