# Methodology

## Question and oracle

Filter Witness answers: **given a Chroma `where` predicate and a Qdrant filter
meant to replace it, is there a Chroma-valid metadata record that both engines
classify differently?** The oracle is the pair of real engines, pinned for this
snapshot:

- **Chroma 1.5.9** (`chromadb` package, in-process `EphemeralClient`)
- **Qdrant 1.21.0** (`qdrant/qdrant:v1.21.0`, REST API on loopback)

The checker never runs embedding models or ANN queries. Each candidate record
is stored as a point with a tiny fixed 2-D vector `[1.0, 0.0]`; eligibility is
evaluated with exact filter-only APIs:

- Chroma: `collection.get(where=...)` (no query vector, matching IDs returned)
- Qdrant: `POST /collections/{name}/points/scroll` with `filter` (no vector)

Every record that differs between the two engines is re-evaluated in an
isolated mini-collection (containing only the witness records) in both engines
before being reported. Engine or verification failures are never counted as
passes.

## Observed semantic rules (Chroma 1.5.9 vs Qdrant 1.21.0)

These are the semantics observed on live engines and encoded in
`src/filter_witness/semantics.py`. The live validation checks the reference
model against the engines on every candidate record for every pair.

| Construct | Chroma 1.5.9 | Qdrant 1.21.0 |
|---|---|---|
| `$eq` / `match.value` | Scalar-only equality; arrays never equal a scalar. Int and float compare numerically (`5 == 5.0`); bool is distinct from int. | Matches scalar equal **or any array element** equal. Int and float payloads are distinct (`match.value 5` does not match `5.0`); bool is distinct. |
| `$ne` / `match.except` / `must_not match.value` | `$ne` is complement of `$eq`: includes missing fields and arrays. | `MatchExcept([v])` requires the field present; scalar != v, or array with at least one element != v. Missing fields do **not** match. `must_not match.value(v)` includes missing fields but excludes arrays containing `v`. |
| `$in` / `$nin` vs `match.any` / `match.except` | Scalar-only membership; `$nin` includes missing fields and arrays. | `MatchAny`/`MatchExcept` test scalar or any array element; `MatchExcept` excludes missing fields. |
| `$contains` / `$not_contains` | `$contains` matches arrays containing the value (scalar fields do not match). `$not_contains` is its complement, so it includes scalars (even equal to the value) and missing fields. | `MatchValue` matches scalar or array element; `MatchExcept` is element-wise and excludes missing. There is no exact scalar-vs-array type predicate in filters. |
| Ranges (`$gt/$gte/$lt/$lte`, Qdrant `range`) | Numeric scalar only; arrays, strings, bools, missing fields never match. Int/float compare numerically. | Numeric range matches if the scalar or **any array element** satisfies the complete bound set. Missing/strings/bools do not match. |
| `is_empty` | No metadata-filter `is_empty` operator in Chroma 1.5.9; Chroma metadata cannot store null or empty arrays. | `IsEmptyCondition` matches missing fields, null, or empty arrays. |
| Boolean | `$and`/`$or` require at least two children; no `$not` operator. | `must` = all, `must_not` = none, `should` = at least one (if present); clauses combine with AND; nested filters allowed. |
| Metadata domain | Strings, ints, floats, bools and **non-empty homogeneous arrays**; empty metadata dict rejected; null rejected. | JSON payloads including arrays/null/empty arrays, but the source Chroma domain excludes those. |

Important consequences seen in the adapter results:

- Qdrant `match.value`, `match.any`, and `range` evaluate arrays element-wise,
  while the corresponding Chroma scalar operators do not. The LlamaIndex
  translators map between them directly, so any array-valued metadata field can
  change eligibility.
- Qdrant `match.except` (used for LlamaIndex `!=`/`nin`) excludes missing fields
  and accepts arrays if one element is outside the exclusion list; Chroma
  `$ne`/`$nin` include missing fields.
- Chroma compares ints and floats by numeric value; Qdrant `match.value` does
  not.

## Candidate generation and minimality

`generate_candidates(source_where, destination_filter, max_candidates=600)`
works in four steps:

1. **Scan** both filters (`filters.scan_filter_pair`): validate structure and
   collect every referenced field with its typed literals (preserving int vs
   float vs bool vs string), range flags and `is_empty` flags. Fields with no
   literal (for example only `is_empty`) receive a default string literal so
   present/absent cases exist.
2. **Field domain**: for every field build deterministic variants:
   - missing field;
   - exact scalar literals, `""` and an alternate string for string fields;
   - numeric literal ±1 and cross-type int/float variant;
   - bool `True`/`False`;
   - non-empty homogeneous arrays of length 1–2: `[v]`, `[v, other]`, `[other, v]`,
     literal pairs, and numeric boundary arrays `[n-1]`, `[n+1]`, `[n, n+1]`,
     `[n-1, n]`.
   Mixed-type arrays are never generated because Chroma rejects them.
3. **Records**: the empty record `{}` (all fields missing), every single-field
   value, and Cartesian combinations of top per-field variants (missing, up to
   five scalars, up to three arrays) for multi-field filters.
4. **Ordering and cap**: deduplicate by canonical JSON, sort by
   `(present_fields, total_values, array_fields, json_length, json)` and keep
   at most `max_candidates`. The first differing index is therefore the primary
   minimal witness; up to three minimal witnesses are reported and re-verified
   in isolation.

Chroma rejects empty metadata dicts. Only when a logical record has no fields
(`{}`) does the engine receive a padding attribute (`__fw_pad: "1"`); the pad
key is reserved, never appears in supported filters, and is omitted from the
displayed logical witness.

Candidate generation is a bounded search, not a proof of global equivalence. A
control reported `equivalent` means both real engines agreed on all generated
candidate records (7–49 records per built-in control, 9–343 for adapter pairs),
and the reference model agreed with both. Counterexamples, by contrast, are
concrete verified records.

## Engine isolation and the Chroma 1.5.9 ephemeral discovery

`ChromaEngine` creates a fresh ephemeral system for **every** eligibility
evaluation (`SharedSystemClient.clear_system_cache()` followed by a new
`EphemeralClient`), inserts the candidate records with explicit embeddings,
queries with `get(where=..., limit=...)`, and deletes the collection.

This is deliberate. During development, reusing one Chroma process across many
rapidly created/deleted collections caused stale metadata from earlier
collections to appear in later collections (for example, candidate index 0 in a
boolean-field control gained values from prior pairs and produced spurious
source matches). Isolating each evaluation removed the leakage, the reference
model then agreed with every live Chroma result, and `tests/test_live.py`
includes a regression test that reproduces the triggering pair sequence. This
is a harness isolation requirement for Chroma 1.5.9 in-process use, not a claim
about Chroma servers.

`QdrantEngine` talks to the REST API with the standard library: `PUT
/collections/{name}` (2-D cosine vectors), `PUT /collections/{name}/points`,
`POST /collections/{name}/points/scroll` with the native filter JSON, and
`DELETE /collections/{name}`. Each collection uses a unique name and is deleted
in `finally`. Payload indexes are not created; on small collections Qdrant
performs exact filtering, which is what eligibility checks require. Qdrant's
`match.text` semantics are not implemented in the reference model; reference
comparison is skipped if such a filter is supplied.

## Adapter discrepancy experiment

`src/filter_witness/adapters.py` constructs 19 real
`llama_index.core.vector_stores.types.MetadataFilters` inputs and passes each
through the translation code called by the two vector-store adapters:

- Chroma: `llama_index.vector_stores.chroma.base._to_chroma_filter`
- Qdrant:
  `llama_index.vector_stores.qdrant.base.QdrantVectorStore._build_subfilter`
  serialized with Pydantic `model_dump(mode="json", by_alias=True,
  exclude_none=True)`

Pinned packages: `llama-index-core==0.14.26`,
`llama-index-vector-stores-chroma==0.7.0`,
`llama-index-vector-stores-qdrant==0.11.0`, `qdrant-client==1.21.0`,
`chromadb==1.5.9`.

Cases cover shared operators (`==`, `!=`, `>`, `>=`, `<`, `<=`, `in`, `nin`),
numeric int/float values, multi-field AND/OR, nested filters, and four
capability cases (`is_empty`, `contains`, `NOT` condition, `text_match`).
Outcomes:

- Both translators return filters (15 cases) → each pair is run through the
  same checker; a differing result is a **silent discrepancy** with a verified
  witness.
- One or both translators raise (4 cases) → recorded as a capability gap, not a
  silent corruption.
- `MetadataFilter` Pydantic validation rejects bool values in this LlamaIndex
  version, so bool cases were not part of the adapter experiment.

## Scoring and success criteria

Result statuses for a pair with `expected`:

- `expected="different"` → `detected` if engines differ on a verified witness;
  `missed` otherwise.
- `expected="equivalent"` → `clean` if engines agree on all candidates;
  `false_alarm` if any witness differs.
- `expected=None` (adapter cases) → `different` or `equivalent`.
- `engine_error`, `verification_error`, `invalid_filter` are errors, never
  passes.

Snapshot criteria (`experiments/run_validation.py` requires all):

| Criterion | Required | Observed |
|---|---:|---:|
| Deliberately incorrect translations detected | 30 / 30 | 30 / 30 |
| Equivalent controls clean | 30 / 30 | 30 / 30 |
| False alarms on controls | 0 | 0 |
| Documented semantics mismatch detected | 1 / 1 | 1 / 1 |
| Real adapter discrepancies (silent, verified) | ≥ 2 | 15 |
| Adapter capability gaps recorded | > 0 | 4 |
| Engine / verification errors | 0 | 0 |
| Reference model agrees with live engines | all | 61/61 built-in pairs + 15/15 adapter pairs |

These snapshot thresholds are enforced by the retroactive gate in `GATE.md`
and `experiments/check_gate.py`, which recomputes observed values from the
checked-in report rows and fails closed on missing or tampered evidence.

## Limitations

- Native filter JSON subset only: no SQL/LangChain expression parsing; geo,
  `HasId`, nested object paths, dates/times, `min_should` and other Qdrant
  clauses are outside v0.1.
- Chroma-invalid metadata values (null, empty arrays, mixed-type arrays) are
  excluded because they cannot exist in the source Chroma collection.
- Candidate search is bounded (`--max-candidates` default 600). Clean controls
  are verified on the generated domain, not proven equivalent for every
  possible metadata value/type combination.
- Engines are pinned snapshots (Chroma 1.5.9, Qdrant 1.21.0); future releases
  may change semantics or add `exact array` matching.
- Chroma runs in-process and required a fresh system per evaluation due to the
  observed ephemeral metadata leakage; Qdrant ran without payload indexes,
  only exact eligibility was queried, and no ANN/ranking behavior was tested.
- The 30 incorrect translations are project-constructed from documented or
  observed semantic gaps; they are not independent production translations.
  Adapter evidence comes from one real adapter pair (LlamaIndex).
- No upstream issues or PRs were filed automatically.
