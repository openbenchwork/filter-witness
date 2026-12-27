# Filter Witness findings — v0.1.0

Snapshot date: **2026-12-27**  
Engines: **Chroma 1.5.9** (in-process) and **Qdrant 1.21.0** (`qdrant/qdrant:v1.21.0`)  
Adapters: `llama-index-vector-stores-chroma==0.7.0`,
`llama-index-vector-stores-qdrant==0.11.0`, `llama-index-core==0.14.26`,
`qdrant-client==1.21.0`  
No paid APIs, real models, model weights, GPUs, embeddings, or secrets were used.
All engine traffic is loopback/local; vectors are 2-D synthetic `[1.0, 0.0]`.

## 1. Verdict against the proposal's criteria

| Criterion | Result |
|---|---|
| Detect **30 deliberately incorrect translations** | **30 / 30 detected**; each has a minimal witness verified in isolation against Chroma and Qdrant (428 candidate records evaluated across the 30 pairs) |
| **Zero false alarms on 30 equivalent controls** | **30 / 30 clean**; both engines agreed on all 339 candidate records; 0 false alarms, 0 errors |
| Plus **two real adapter or migration discrepancies** | **15 / 15** real LlamaIndex shared-operator filters disagree, with isolated witnesses verified in both engines, across one real adapter pair; **4 capability gaps** recorded |
| Engine / verification errors | **0** in 61 built-in pairs + 15 adapter pairs |
| Reference model vs live engines | **0 disagreements** across 774 built-in + 593 adapter = **1,367 candidate records** (each compared against both live engines) |
| Kill criterion: "No real discrepancies across 40 independently sourced translation examples" | **Not run as written.** 40 independently sourced production translations were not assembled; evidence is 15 real shared-operator adapter filters, 30 constructed wrong pairs, 30 constructed controls, and 1 documented semantic pair. No demand/adoption conclusion is claimed |
| Automatic upstream filing | None. Reports are for human review |

Raw evidence:

- [`reports/validation.json`](validation.json) / [`validation.csv`](validation.csv) / [`validation.md`](validation.md) — all 61 built-in pairs with filters, generated candidates, witnesses, engine results, highlights, and model agreement.
- [`reports/adapter-discrepancies.json`](adapter-discrepancies.json) / [`adapter-discrepancies.md`](adapter-discrepancies.md) — all 19 real adapter inputs, generated Chroma/Qdrant filters, translator errors, and live checks.
- [`reports/corpus.json`](corpus.json) — built-in pair manifest.
- `tests/test_live.py` — live semantics guard, full corpus, adapter discrepancies, and Chroma isolation regression.

## 2. Built-in corpus results

### 30 deliberately incorrect translations

The 30 pairs in `src/filter_witness/corpus.py` are constructed from documented
and observed semantic differences. Each row's witness is the minimal generated
record; all primary witnesses re-verified in an isolated mini-collection in both
engines. `Chroma`/`Qdrant` columns are that engine's eligibility for the witness
(`True` = record qualifies).

| # | Pair / mistranslation | Minimal witness | Chroma | Qdrant |
|---:|---|---|---:|---:|
| 1 | `inc-01` Chroma `$eq red` → Qdrant `match.value red` | `{"color": ["red"]}` | false | true |
| 2 | `inc-02` `$in [red,blue]` → `match.any [red,blue]` | `{"color": ["red"]}` | false | true |
| 3 | `inc-03` `$contains red` → `match.value red` | `{"color": "red"}` | false | true |
| 4 | `inc-04` `$not_contains red` → `must_not match.value red` | `{"color": "red"}` | true | false |
| 5 | `inc-05` `$not_contains red` → `match.except [red]` | `{}` (missing; see also §4) | true | false |
| 6 | `inc-06` `$not_contains red` → `must_not match.any [red]` | `{"color": "red"}` | true | false |
| 7 | `inc-07` `$ne red` → `match.except [red]` | `{}` (missing) | true | false |
| 8 | `inc-08` `$ne red` → `must_not match.value red` | `{"color": ["red"]}` | true | false |
| 9 | `inc-09` `$nin [red,blue]` → `match.except [red,blue]` | `{}` (missing) | true | false |
| 10 | `inc-10` `$nin [red,blue]` → `must_not match.any [red,blue]` | `{"color": ["red"]}` | true | false |
| 11 | `inc-11` `$in [red,blue]` → `match.value red` | `{"color": "blue"}` | true | false |
| 12 | `inc-12` `$eq 5` → `match.value 5` | `{"score": 5.0}` | true | false |
| 13 | `inc-13` `$in [5]` → `match.any [5]` | `{"score": 5.0}` | true | false |
| 14 | `inc-14` `$eq true` → `match.value 1` | `{"flag": 1}` | false | true |
| 15 | `inc-15` `$eq true` → `match.value true` | `{"flag": [true]}` | false | true |
| 16 | `inc-16` `$gt 5` → Qdrant `range gt=5` | `{"score": [6]}` | false | true |
| 17 | `inc-17` `$lt 5` → `range lt=5` | `{"score": [4]}` | false | true |
| 18 | `inc-18` `$gte 5` → `range gt=5` (boundary) | `{"score": 5}` | true | false |
| 19 | `inc-19` `$lte 5` → `range lt=5` (boundary) | `{"score": 5}` | true | false |
| 20 | `inc-20` `$gt 5` → `range gte=5` (boundary) | `{"score": 5}` | false | true |
| 21 | `inc-21` `$lt 5` → `range lte=5` (boundary) | `{"score": 5}` | false | true |
| 22 | `inc-22` `$gt 5` → `must_not range lte=5` | `{}` (missing) | false | true |
| 23 | `inc-23` `$gte 2 AND $lte 5` → `range gte=2,lte=5` | `{"score": [2]}` | false | true |
| 24 | `inc-24` `$gt 5` → `range gt=6` (threshold) | `{"score": 6}` | true | false |
| 25 | `inc-25` AND of atoms → Qdrant `should` (OR) | `{"color": "red"}` | false | true |
| 26 | `inc-26` OR of atoms → Qdrant `must` (AND) | `{"color": "red"}` | true | false |
| 27 | `inc-27` range AND (2 < score < 5) → Qdrant `should` (OR) | `{"score": 1}` | false | true |
| 28 | `inc-28` range OR (score < 2 or > 5) → Qdrant `must` (AND) | `{"score": 1}` | true | false |
| 29 | `inc-29` two-field AND → Qdrant keeps only first condition | `{"color": "red"}` | false | true |
| 30 | `inc-30` `A AND (Bx OR By)` → `(A AND Bx) OR By` | `{"b": "y"}` | false | true |

The minimality ordering selected missing-field records first where that is the
smallest difference (`{}` has cost `[0, 0, 0, 2, "{}"]`), scalar records next
(`{"score": 5.0}` cost `[1, 1, 0, 13, ...]`), then length-1 arrays
(`{"color": ["red"]}` cost `[1, 1, 1, 17, ...]`), and multi-field records only
when single-field records agree. For example, the `{}` witness uses Chroma's
required non-empty metadata padding (`{"__fw_pad": "1"}`) in both engines; the
pad key is reserved and absent from filters and displayed witnesses.

### 30 equivalent controls — zero false alarms

All 30 controls returned identical eligibility in both engines on every
candidate record (339 candidate checks total; 7–49 per control), and the
reference model matched. Families:

| Family | Count | Example IDs | Basis |
|---|---:|---|---|
| `E(v) ↔ match.value` identity | 9 | `ctl-01`…`ctl-09` | Chroma `$eq v OR $contains v` equals Qdrant scalar-or-array-element match for string/bool values |
| `N(v) ↔ must_not match.value` complement | 6 | `ctl-10`…`ctl-15` | De Morgan: `$ne v AND $not_contains v` is complement of `E(v)` |
| OR identities via `should` / `match.any` | 5 | `ctl-16`…`ctl-20` | OR of `E(v)` atoms equals Qdrant `should` / `match.any` |
| Complement of OR via `must_not match.any` | 3 | `ctl-21`…`ctl-23` | AND of `N(v)` atoms |
| Double negation / nested `must` | 3 | `ctl-24`…`ctl-26` | Qdrant nested filters/negation identities |
| Multi-field AND + reordering | 2 | `ctl-27`, `ctl-28` | Commutativity of AND over two aligned atoms |
| Range contradiction | 1 | `ctl-29` | `gt 5 AND lte 5` vs `must Range(gt5)` + `must_not Range(gt5)` — neither matches anything |
| Boolean tautology | 1 | `ctl-30` | `E(v) OR N(v)` vs Qdrant `should [match.value, must_not match.value]` — all records match |

Caveat: these controls are equivalent by construction and verified over the
bounded candidate domain; this is not a proof for arbitrary metadata schemas
outside the subset.

## 3. Real adapter discrepancies — LlamaIndex Chroma vs Qdrant

`experiments/run_validation.py` calls the actual helper functions used by the
LlamaIndex vector stores (`_to_chroma_filter` for Chroma,
`QdrantVectorStore._build_subfilter` for Qdrant) on 19 identical
`MetadataFilters` inputs. 15 cases produced filters on both sides; **all 15**
disagree on at least one Chroma-valid metadata record. 4 cases could not be
translated by one/both adapters (capability gaps).

| Case | Input filter | Generated Chroma / Qdrant | Minimal witness (Chroma / Qdrant) | Mechanism |
|---|---|---|---|---|
| `adapter-01-eq-str` | `color == 'red'` | `{"color":{"$eq":"red"}}` / `match.value red` | `{"color":["red"]}` (false / true) | array membership (§A) |
| `adapter-02-ne-str` | `color != 'red'` | `{"color":{"$ne":"red"}}` / `match.except ["red"]` | `{}` (true / false) | missing field + array (§B) |
| `adapter-03-in-str-list` | `color in ['red','blue']` | `$in` / `match.any [red,blue]` | `{"color":["red"]}` (false / true) | array membership (§A) |
| `adapter-04-nin-str-list` | `color nin ['red','blue']` | `$nin` / `match.except [red,blue]` | `{}` (true / false) | missing field + array (§B) |
| `adapter-05-gt-int` | `score > 5` | `$gt 5` / `range gt=5.0` | `{"score":[6]}` (false / true) | range on arrays (§A) |
| `adapter-06-gte-int` | `score >= 5` | `$gte 5` / `range gte=5.0` | `{"score":[5]}` (false / true) | range on arrays (§A) |
| `adapter-07-lt-int` | `score < 5` | `$lt 5` / `range lt=5.0` | `{"score":[4]}` (false / true) | range on arrays (§A) |
| `adapter-08-lte-int` | `score <= 5` | `$lte 5` / `range lte=5.0` | `{"score":[4]}` (false / true) | range on arrays (§A) |
| `adapter-09-eq-int` | `score == 5` | `$eq 5` / `match.value 5` | `{"score":5.0}` (true / false) | int/float equality (§C) |
| `adapter-10-eq-float` | `score == 5.0` | `$eq 5.0` / `range gte=5.0,lte=5.0` | `{"score":[5.0]}` (false / true) | range on arrays (§A) |
| `adapter-11-gt-float` | `rating > 4.5` | `$gt 4.5` / `range gt=4.5` | `{"rating":[5.5]}` (false / true) | range on arrays (§A) |
| `adapter-12-in-int-list` | `score in [5,6]` | `$in [5,6]` / `match.any [5,6]` | `{"score":5.0}` (true / false) | int/float equality (§C) |
| `adapter-13-and-two-eq` | AND(`color=='red'`, `tenant=='a'`) | Chroma `$and` / Qdrant `must` | `{"color":"red","tenant":["a"]}` (false / true) | compound array (§A) |
| `adapter-14-or-two-eq` | OR(`color=='red'`, `tenant=='a'`) | Chroma `$or` / Qdrant `should` | `{"tenant":["a"]}` (false / true) | compound array (§A) |
| `adapter-15-nested-and-or` | `color=='red' AND (tenant=='a' OR region=='eu')` | nested `$and`/`$or` / nested `must`/`should` | `{"color":"red","tenant":["a"]}` (false / true) | compound array (§A) |

Difference counts across generated candidates: 3, 2, 8, 5, 4, 8, 4, 8, 4, 3,
2, 8, 15, 27, and **147 of 343** for the nested filter. All 15 primary
witnesses were re-verified in isolated mini-collections on both engines; every
reference-model comparison agreed with both live engines.

Mechanisms:

- **A. Qdrant array element matching vs Chroma scalar-only operators.**
  Qdrant `MatchValue`, `MatchAny`, and `Range` accept an array when any element
  matches; Chroma `$eq`, `$in`, and ranges never match an array. Chroma
  `$contains` exists for arrays, but LlamaIndex maps `==`/`in`/ranges directly
  to Qdrant operators without accounting for the array dimension. This affects
  11 of the 15 shared filters plus the compound cases.
- **B. Missing fields and arrays in `MatchExcept`.** Chroma `$ne`/`$nin`
  include documents missing the field and treat array values as whole unequal
  values. Qdrant `MatchExcept` requires the field to exist (so missing fields
  do not match) and evaluates arrays element-wise (`["red","blue"]` satisfies
  `except ["red"]` because `"blue"` is outside). Two shared filters (`!=`,
  `nin`) diverge even on a record with no metadata at all.
- **C. Numeric int/float equality.** Chroma `$eq 5` (and `$in [5]`) matches
  payload `5.0` because numeric comparison is by value. Qdrant
  `MatchValue(5)`/`MatchAny([5])` do not match float payloads. This overlaps
  open issue [run-llama/llama_index#23440](https://github.com/run-llama/llama_index/issues/23440)
  (which references proposed numeric-range fix PR #24207); it is a known
  prior-art reproduction, not claimed as new. `adapter-10` shows the float
  branch (`Range(gte=5.0,lte=5.0)`) then picks up the array-on-range discrepancy
  from §A.

Capability gaps (not silent discrepancies; recorded separately):

| Case | Input filter | Outcome |
|---|---|---|
| `adapter-16-is-empty` | `color is_empty` | Chroma translator raises `ValueError: Filter operator FilterOperator.IS_EMPTY not supported`; Qdrant emits `{"must":[{"is_empty":{"key":"color"}}]}` |
| `adapter-17-contains` | `color contains 'red'` | Chroma raises unsupported operator; Qdrant raises `NotImplementedError` |
| `adapter-18-not-condition` | `NOT(color == 'red')` | Chroma raises `ValueError: Filter condition FilterCondition.NOT not supported`; Qdrant emits `must_not` |
| `adapter-19-text-match` | `color text_match 'red'` | Chroma raises unsupported operator; Qdrant emits `match.text` |

Scope/honesty caveats:

- All 15 silent discrepancies come from **one real adapter pair** (LlamaIndex
  Chroma vs Qdrant vector stores), not 15 independent libraries. The success
  criterion "two real adapter or migration discrepancies" is exceeded as
  verified cases and mechanisms, not as independent maintainer confirmations.
- None of the array/missing/range cases were found as explicit reports in the
  bounded prior-art search; they are **not maintainer-confirmed** and no
  upstream issue/PR was filed. Issue #23440 covers the numeric int/float case.
- The LlamaIndex `MetadataFilter` Pydantic model rejects bool values, so bool
  adapter translations were not part of the adapter array; bool semantics are
  covered in the built-in corpus.

## 4. The documented `$not_contains` vs `match.except` mismatch

The proposal motivated the project with Chroma `$not_contains "red"` versus
Qdrant `match.except(["red"])`. `reports/validation.json` includes this pair
(`doc-01`) with forced highlight records:

| Forced record | Chroma `$not_contains "red"` | Qdrant `match.except(["red"])` | Differs |
|---|---|---:|---:|
| `{"color": ["red", "blue"]}` | false | true | yes |
| `{"color": "red"}` | true | false | yes |
| `{}` (color missing) | true | false | yes |

The array row confirms the documented concern: Qdrant accepts `["red","blue"]`
because `"blue"` is outside the exclusion list, while Chroma excludes it. The
scalar row and missing-field row are additional consequences of mapping a
complement-array operator to `match.except`. The general checker's minimal
witness is `{}` (smallest cost), and the pair is also part of the 30 incorrect
translations (`inc-05`; four candidate records differ).

## 5. Reference model agreement and Chroma isolation finding

- The pure-Python reference semantics in `src/filter_witness/semantics.py`
  matched both live engines on **every** candidate record: 774 built-in
  candidate records and 593 adapter candidate records (1,367 records; each
  checked against Chroma and Qdrant). Built-in model agreement: 61/61 pairs;
  adapter: 15/15.
- **Chroma 1.5.9 ephemeral leak:** While running the corpus in one process,
  reusing a single `EphemeralClient` across rapidly created/deleted collections
  caused metadata from previous collections to bleed into later ones (spurious
  witness records such as missing fields matching `$contains`). Clearing
  `SharedSystemClient`'s cache and creating a fresh `EphemeralClient` for each
  evaluation eliminated the leakage. The checked-in results use that isolation;
  `test_live_chroma_engine_does_not_leak_between_evaluations` guards the
  triggering sequence. This is documented as a harness/isolation requirement
  and was not filed upstream (no maintainer confirmation).

## 6. Prior art and novelty

Bounded search on 2026-12-27:

- [Qdrant Chroma migration tutorial](https://qdrant.tech/documentation/tutorials-operations/chroma-hybrid-retrieval-migration/):
  recommends capturing a representative query baseline and translating
  equality to `MatchValue`, ranges to `Range`; worked example has scalar-only
  fields. No automated witness finder.
- [qdrant/migration](https://github.com/qdrant/migration) (cloned source
  inspected): migrates vectors/payload/IDs; no Chroma filter translation.
- [Qdrant migration data-integrity guidance](https://qdrant.tech/documentation/migration-guidance/data-integrity/):
  warns that array-to-single-value changes break array-containment filters.
- [Chroma metadata filtering docs](https://docs.trychroma.com/docs/querying-collections/metadata-filtering)
  and [Chroma filtering with where](https://docs.trychroma.com/cloud/search-api/filtering):
  document `$nin` matching absent keys and `$not_contains` excluding arrays
  containing the value; arrays are a distinct metadata type.
- [Qdrant filtering docs](https://qdrant.tech/documentation/search/filtering/):
  explicitly illustrate `match.except` accepting `["black","green"]` for
  exclusion list `["black","yellow"]`. [Qdrant #11873](https://github.com/qdrant/qdrant/issues/11873)
  requests exact whole-array matching.
- [run-llama/llama_index#23440](https://github.com/run-llama/llama_index/issues/23440)
  (open, 2026-10-09): numeric `EQ`/`NE` int/float behavior in llama-index's
  Qdrant translator; comment references PR #24207 for numeric ranges. Our
  `adapter-09`/`adapter-12` reproduce the numeric equality portion.
- [run-llama/llama_index#19152](https://github.com/run-llama/llama_index/issues/19152)
  (closed): older Qdrant translator coerced `IN` values to strings; not
  reproduced on 0.11.0 (our `adapter-03`/`adapter-12` use native lists).
- [Qdrant filtering pitfalls](https://qdrant.tech/documentation/search-design/vector-search-filtering/)
  repeats that floats need `range`, matching the translator's float-EQ branch.

No existing general tool was found that synthesizes metadata counterexamples
and verifies paired native predicates against both real engines. Novelty
confidence is **medium-high within bounded searched evidence**, not a global
uniqueness claim; internal vendor suites or portable filter compilers could
cover the same ground independent of public search.

## 7. Limitations

- The 30 incorrect translations are constructed by this project from documented
  or observed differences; they measure detection recall on known mistake
  classes, not the frequency of such mistakes in real migrations.
- Equivalent controls are verified on a bounded generated domain (7–49 records
  per control); results are not a formal proof of filter equivalence for all
  possible metadata.
- One real adapter pair is tested (LlamaIndex 0.7.0/0.11.0); the 15 discrepancies
  are not independent maintainer confirmations. Only 4 capability-gap examples
  and 15 shared-operator examples were evaluated, not 40 independently sourced
  production translations.
- Chroma cannot store null, empty arrays, or mixed-type arrays; those source
  values are outside the domain. Qdrant filters were exercised without payload
  indexes on 2-D vectors and exact scroll/get eligibility only.
- Chroma runs in-process with per-evaluation system isolation because of the
  observed ephemeral leak; Qdrant is pinned to 1.21.0 and Chroma to 1.5.9.
- Qdrant `match.text` semantics are not implemented in the reference model;
  geo, nested object paths, dates/times, `HasId`, and ANN ranking are out of
  scope.
- No upstream issues or PRs were filed. No adoption/demand conclusion is
  claimed.

## 8. Reproduce

```bash
uv sync --extra dev --extra engines --extra adapters
uv run ruff check .
uv run pytest -q -m "not live"
docker run -d --rm --name fw-qdrant -p 127.0.0.1:16333:6333 qdrant/qdrant:v1.21.0
FILTER_WITNESS_QDRANT_URL=http://127.0.0.1:16333 uv run pytest -q -m live
FILTER_WITNESS_QDRANT_URL=http://127.0.0.1:16333 \
  uv run python experiments/run_validation.py \
  --qdrant-url http://127.0.0.1:16333 --output-dir reports
```
