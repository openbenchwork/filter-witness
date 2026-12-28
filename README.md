# Filter Witness

[![CI](https://github.com/openbenchwork/filter-witness/actions/workflows/ci.yml/badge.svg)](https://github.com/openbenchwork/filter-witness/actions/workflows/ci.yml)

**Counterexample checker for Chroma ↔ Qdrant metadata filter translations.**

When an application moves from Chroma to Qdrant, metadata filters are rewritten
into a different filter language. A translation can look reasonable yet select
a different set of documents. Filter Witness accepts a paired native Chroma
`where` object and Qdrant `filter`, generates minimal metadata records ordered
by simplicity, and checks eligibility against **real Chroma and Qdrant engines**
until it finds a distinguishing record — or confirms agreement over the search
domain.

Everything is CPU-only and deterministic: tiny synthetic vectors, no embedding
models, no GPU, no paid APIs, and loopback-only services.

## Snapshot — 2026-12-27

Oracle engines: **Chroma 1.5.9**, **Qdrant 1.21.0** (`qdrant/qdrant:v1.21.0`).

| Check | Result |
|---|---|---|
| Deliberately incorrect translations detected | **30 / 30** with verified minimal witnesses |
| Equivalent controls with zero false alarms | **30 / 30** clean (0 false alarms) |
| Documented `$not_contains` vs `match.except` mismatch | **1 / 1** detected, all three highlight records verified |
| Real LlamaIndex adapter discrepancies | **15 / 15** shared-operator filters disagree (all witnesses verified; 4 capability gaps recorded) |
| Engine / verification errors | **0** across 61 built-in pairs + 15 adapter pairs |
| Reference-model agreement with live engines | **100%** on all 774 built-in candidate records + 593 adapter candidate records |
| Retroactive gate ([`GATE.md`](GATE.md), [`reports/gate.json`](reports/gate.json)) | **`gate_passed=true`** — 6/6 success criteria passed, 0/4 kill criteria triggered; evidence SHA-256 pinned |
| Tests | **84 passed** (80 offline, 4 live) incl. gate freshness/tamper/fail-closed tests |

### Built-in corpus (30 wrong + 30 controls + 1 documented)

- **30 deliberately incorrect translations** in
  [`src/filter_witness/corpus.py`](src/filter_witness/corpus.py): scalar
  equality, `$in`/`$nin`, `$contains`/`$not_contains`, missing fields, arrays,
  numeric ranges and boundaries, int/float and bool typing, Boolean AND/OR,
  multi-field dropped conditions and precedence errors.
  - Every wrong pair is detected with a minimal witness verified in isolation
    against both engines; **zero** missed.
- **30 equivalent controls**: cross-engine identities built from
  `Chroma $eq OR $contains` ↔ `Qdrant match.value` and its complement
  (`$ne AND $not_contains` ↔ `must_not match.value`), OR/AND compositions,
  double negation, nested filters, multi-field reordering, range contradiction,
  and a tautology.
  - Every control produces **identical eligibility** in Chroma and Qdrant on
    every candidate record (7–49 records per control; 339 candidate checks
    total); **zero false alarms**.
- **1 documented mismatch**: Chroma `$not_contains "red"` vs Qdrant
  `match.except(["red"])` (the proposal's motivating semantics), verified on
  forced records:

  | Metadata record | Chroma `$not_contains "red"` | Qdrant `match.except(["red"])` |
  |---|---|---|
  | `{"color": ["red", "blue"]}` | excluded | **accepted** |
  | `{"color": "red"}` | **accepted** | excluded |
  | `{}` (field missing) | **accepted** | excluded |

  Only the first row is the documented array-element difference; the scalar and
  missing-field rows are additional divergences found by the checker.

### Real adapter discrepancies: LlamaIndex Chroma vs Qdrant

Using the actual translation helpers from
`llama-index-vector-stores-chroma==0.7.0` and
`llama-index-vector-stores-qdrant==0.11.0` on identical `MetadataFilters`
objects:

- **19** `MetadataFilters` cases tested.
- **15 / 15** shared-operator filters produce semantically different Chroma and
  Qdrant filters on Chroma-valid metadata. Each discrepancy has an isolated,
  engine-verified minimal witness.
- **4 capability gaps**: Chroma's translator rejects `IS_EMPTY` and
  `TEXT_MATCH` and the `NOT` condition; both translators reject `CONTAINS`.

Grouped by mechanism (not independent frameworks — all 15 are in one real
adapter pair):

1. **Array membership via scalar operators** (`==`, `in`, ranges): LlamaIndex
   maps to Qdrant `MatchValue`/`MatchAny`/`Range`, which match any array element,
   while Chroma `$eq`/`$in`/ranges are scalar-only. Minimal witnesses:
   `{"color": ["red"]}`, `{"score": [6]}`, `{"score": [5]}`.
2. **Missing fields and arrays in inequality** (`!=`, `nin`): Qdrant
   `MatchExcept` excludes missing fields and accepts arrays with any element
   outside the exclusion list; Chroma `$ne`/`$nin` include missing fields and
   treat arrays as whole values. Minimal witness: `{}` (missing field), plus
   array records such as `{"color": ["red"]}`.
3. **Numeric type handling** (`== 5`): Chroma `$eq 5` matches payload `5.0`;
   Qdrant `MatchValue(5)` does not. Minimal witness: `{"score": 5.0}`. This
   overlaps open
   [run-llama/llama_index#23440](https://github.com/run-llama/llama_index/issues/23440)
   (prior-art reproduction, not a new claim).
4. **Compound Boolean filters** compound the array/missing differences
   (e.g., AND-of-equalities differs on 15 of 49 candidates; nested
   AND-of-OR differs on 147 of 343).

Full evidence:
[`reports/findings.md`](reports/findings.md),
[`reports/validation.json`](reports/validation.json),
[`reports/validation.csv`](reports/validation.csv),
[`reports/validation.md`](reports/validation.md),
[`reports/adapter-discrepancies.json`](reports/adapter-discrepancies.json),
[`reports/adapter-discrepancies.md`](reports/adapter-discrepancies.md),
[`reports/corpus.json`](reports/corpus.json).

## Quick start

Requires Python 3.11+, [`uv`](https://docs.astral.sh/uv/), and Docker for the
Qdrant service. Chroma runs in-process.

```bash
uv sync --extra dev --extra engines --extra adapters
uv run ruff check .

# Offline unit + protocol/model tests
uv run pytest -q -m "not live"

# Start pinned Qdrant on loopback (port 16333 is Filter Witness's default)
docker run -d --rm --name fw-qdrant -p 127.0.0.1:16333:6333 qdrant/qdrant:v1.21.0

# Live engine tests
uv run pytest -q -m live

# Recompute the retroactive gate from checked-in evidence (--check verifies freshness without writing)
uv run python experiments/check_gate.py
uv run python experiments/check_gate.py --check

# Reproduce the checked-in reports
uv run python experiments/run_validation.py \
  --qdrant-url http://127.0.0.1:16333 --output-dir reports

# Inspect and run the built-in corpus
uv run filter-witness list
uv run filter-witness check --engines live --qdrant-url http://127.0.0.1:16333

# Run the real LlamaIndex adapter checks
uv run filter-witness adapters --engines live --qdrant-url http://127.0.0.1:16333
```

`--engines model` runs the same checker with the pure-Python reference
semantics (no Chroma/Docker needed); live engines are the authoritative oracle
for checked-in results. `FILTER_WITNESS_QDRANT_URL` overrides the default
`http://127.0.0.1:16333` URL.

### Python API

```python
from filter_witness import FilterPair, check_pair
from filter_witness.engines import ChromaEngine, QdrantEngine

pair = FilterPair(
    id="my-pair",
    category="adapter",
    title="Chroma $eq vs Qdrant match.value",
    source_filter={"color": {"$eq": "red"}},
    destination_filter={"must": [{"key": "color", "match": {"value": "red"}}]},
    expected=None,  # "different" or "equivalent" when asserting an outcome
)
result = check_pair(pair, ChromaEngine(), QdrantEngine())
print(result["verdict"])               # "different"
print(result["primary_witness"])       # minimal record + per-engine eligibility
```

## How the checker works

- **Pair model** (`FilterPair`): native Chroma `where` JSON and native Qdrant
  filter JSON, so adapter output can be tested directly.
- **Validation + scanning** (`src/filter_witness/filters.py`): validates the
  supported structural subset, collects every referenced field and literal
  (preserving int/float/bool/string distinctions), and rejects reserved field
  names.
- **Candidate generation** (`src/filter_witness/candidates.py`): deterministic
  minimal-first domain covering missing fields, exact literals, same-type
  neighbours, cross-type numeric/bool values, empty strings, alternate values,
  and non-empty homogeneous arrays of length 1–2. Records are sorted by
  `(present_fields, total_values, array_fields, json_length, json)` so the first
  distinguishing record is minimal.
  - Records with no fields need one padding attribute because Chroma rejects
    empty metadata dicts; the pad key is never referenced by filters and is
    omitted from the displayed logical witness (`{}`).
- **Live engine oracles** (`src/filter_witness/engines.py`):
  - Chroma: `EphemeralClient`, vectors inserted explicitly, eligibility via
    `collection.get(where=...)`. Each evaluation uses a fresh Chroma system
    (see limitations: Chroma 1.5.9 shared ephemeral state leak).
  - Qdrant: REST API over stdlib HTTP; create collection, upsert points with
    payloads, eligibility via `/points/scroll` with the native filter, delete
    collection. No `qdrant-client` dependency for checking.
  - Every distinguishing record is re-evaluated on an isolated mini-collection
    in both engines to confirm the witness independently.
- **Reference semantics** (`src/filter_witness/semantics.py`): pure-Python
  model of Chroma 1.5.9 and Qdrant 1.21.0 metadata-filter behavior, used by
  unit tests and compared against live engines on every candidate (all agree).
- **Real adapter experiment** (`src/filter_witness/adapters.py`): builds
  `MetadataFilters` objects, calls LlamaIndex's actual Chroma and Qdrant
  translation functions, serializes the results to native filter JSON, and
  runs them through the same checker.

## Supported filter subset and scope

Supported (validated, not silently accepted):

- Chroma `where`: single-field operators `$eq`, `$ne`, `$gt`, `$gte`, `$lt`,
  `$lte`, `$in`, `$nin`, `$contains`, `$not_contains`; `$and`/`$or` with at
  least two children; `None` for match-all.
- Qdrant filter: `must` / `should` / `must_not` clauses (including nested
  filters), field conditions with `match.value` / `match.any` / `match.except` /
  `match.text` (validation only), numeric `range` bounds, and `is_empty`.
- Candidate metadata: Chroma-valid values — string, int, float, bool, missing
  field, and non-empty homogeneous arrays of those scalar types. Chroma 1.5.9
  rejects null metadata and empty/mixed-type arrays, so they are excluded from
  the source domain.
- Eligibility via exact filter-only `get`/`scroll` (no ANN ranking), tiny
  synthetic 2-D vectors, no embedding model.

Out of scope / not modeled (v0.1):

- Geo filters, `HasId`, nested payload paths, datetime/date types, payload
  indexes, ANN score/ranking behavior, collection schema restrictions,
  multi-tenant/database routing, or actual migration tooling.
- Qdrant `match.text` / full-text tokenization semantics are not in the
  reference model (flags as skipped if encountered); native validation only.
- Candidate generation is bounded (`--max-candidates`, default 600). A clean
  result means "no witness in the generated domain", not a proof of global
  filter equivalence for arbitrary unseen metadata.
- No live database introspection: users supply paired native filter objects.
- All results are pinned to the tested versions; real engines may change.

## Prior art and honesty

- [Qdrant's Chroma migration tutorial](https://qdrant.tech/documentation/tutorials-operations/chroma-hybrid-retrieval-migration/)
  recommends recording a query baseline and rewriting equality as
  `MatchValue` and ranges as `Range`; it does not provide automated
  semantic-difference witnesses. Its worked example has scalar-only fields.
- The [qdrant/migration](https://github.com/qdrant/migration) tool copies data
  (vectors, payload, IDs) and, as of this snapshot, does not translate Chroma
  filters itself.
- [Chroma filtering docs](https://docs.trychroma.com/docs/querying-collections/metadata-filtering)
  document `$nin` returning records where the key is absent and
  `$not_contains` excluding arrays that include a value.
  [Qdrant filtering docs](https://qdrant.tech/documentation/search/filtering/)
  document `match.except` matching an array if any element is outside the
  exclusion list; [Qdrant #11873](https://github.com/qdrant/qdrant/issues/11873)
  requests exact whole-array matching.
- [Qdrant migration data-integrity guidance](https://qdrant.tech/documentation/migration-guidance/data-integrity/)
  warns that array-to-single-value conversion breaks array-containment filters.
- [run-llama/llama_index#23440](https://github.com/run-llama/llama_index/issues/23440)
  (open) documents numeric `EQ`/`NE` int-vs-float behavior in LlamaIndex's
  Qdrant translator and references a proposed numeric-range fix; our
  `adapter-09-eq-int`/`adapter-12-in-int-list` results reproduce that known
  issue. `llama_index#19152` (closed) covered an older `IN` string-coercion
  bug that no longer reproduces on 0.11.0.
- A bounded web/GitHub search on 2026-12-27 found no existing general checker
  that generates metadata counterexamples and verifies them against both
  engines. Portable filter compilers or internal vendor suites could exist, so
  novelty confidence is medium-high within searched evidence, not a global
  claim.

Honest assessment:

- The **30 deliberately incorrect translations** are constructed by this
  project from documented/observed semantic differences. They test detection
  power; they are not independently sourced production translations.
- The **30 equivalent controls** are equivalent by construction and verified
  across the generated candidate domain by both live engines and the reference
  model; bounded-domain caveat applies.
- The **15 real adapter discrepancies** all come from one adapter pair
  (LlamaIndex Chroma vs Qdrant vector stores), grouped into several mechanisms.
  Numeric int/float equality is a known issue; the array/missing/range cases
  were not found in the bounded prior-art search but are **not
  maintainer-confirmed**. No upstream issues or PRs were filed; reports are for
  human review.
- The proposal's demand-side kill test ("no real discrepancies across 40
  independently sourced translation examples") was **not assembled as
  written**; the evidence covers 15 real shared-operator adapter filters, 60
  constructed corpus pairs, and 1 documented semantic pair. No demand or
  adoption conclusion is claimed.
- The retroactive gate ([`GATE.md`](GATE.md), [`reports/gate.json`](reports/gate.json))
  uses only the local measurable proposal criteria with unchanged thresholds
  and no external adoption/maintainer clauses; it recomputes from checked-in
  evidence rows with pinned SHA-256 integrity and passes
  (`gate_passed=true`). It does not claim the unexecuted 40-source kill test;
  its zero-discrepancy kill is applied to the checked-in real adapter evidence.
- A harness discovery: Chroma 1.5.9's shared `EphemeralClient` system leaked
  metadata between rapidly created/deleted collections in one process. Filter
  Witness isolates every evaluation with a fresh Chroma system; a regression
  test verifies this, and the reference model agrees with every live evaluation.

## Repository layout

```text
src/filter_witness/
  models.py       FilterPair, Candidate, canonical JSON helpers
  filters.py      validation and literal scanning for Chroma/Qdrant filters
  semantics.py    pure-Python reference semantics for both engines
  candidates.py   deterministic minimal-first metadata record generator
  engines.py      live Chroma/Qdrant engines + reference engines
  checker.py      paired evaluation, witness isolation, highlights, model check
  corpus.py       30 incorrect translations, 30 controls, documented example
  adapters.py     real LlamaIndex Chroma/Qdrant translator experiment
  reporting.py    summaries and JSON/CSV/Markdown export
  cli.py          filter-witness list|check|adapters
experiments/
  run_validation.py  full live validation + adapter report generator
  check_gate.py      retroactive gate recomputation + fail-closed integrity check
GATE.md                           retroactive gate derivation, thresholds, result
reports/
  validation.json|csv|md         built-in corpus results and witnesses
  adapter-discrepancies.json|md  real LlamaIndex adapter evidence
  corpus.json                    built-in pair manifest
  findings.md                    detailed findings, prior art, limitations
  gate.json                      computed gate result (criteria, kills, evidence sha256)
  evidence-sha256.json           pinned SHA-256 integrity manifest for gate evidence
docs/methodology.md              semantics, oracle, candidate ordering, limits
tests/                           84 tests: 80 offline unit/model/adapter/gate + 4 live engine tests
```

## License

Apache-2.0. See [LICENSE](LICENSE).
