# Changelog

## [0.1.0] - 2026-12-27

Initial public release.

### Added

- **Filter pair checker** (`src/filter_witness/checker.py`, `candidates.py`):
  - deterministic, minimal-first metadata candidate generation covering
    missing fields, scalars, cross-type int/float/bool variants, neighbours,
    empty/alternate strings, and non-empty homogeneous arrays;
  - live eligibility comparison between Chroma and Qdrant with isolated
    mini-collection witness verification, forced highlight records, and a
    reference-model agreement check.
- **Native filter validation and literal scanning**
  (`src/filter_witness/filters.py`) for Chroma `where` objects
  (`$eq/$ne/$gt/$gte/$lt/$lte/$in/$nin/$contains/$not_contains`, `$and/$or`)
  and Qdrant filters (`must/should/must_not`, `match.value/any/except/text`,
  `range`, `is_empty`).
- **Live engines** (`src/filter_witness/engines.py`): in-process Chroma 1.5.9
  with fresh-system isolation per evaluation, Qdrant 1.21.0 REST scroll
  engine using only the standard library, plus pure-Python reference engines.
- **Built-in corpus** (`src/filter_witness/corpus.py`): 30 deliberately
  incorrect Chroma↔Qdrant translations, 30 equivalent controls, and 1
  documented `$not_contains` vs `match.except` pair with forced highlight
  records.
- **Real adapter experiment** (`src/filter_witness/adapters.py`): runs actual
  `llama-index-vector-stores-chroma==0.7.0` and
  `llama-index-vector-stores-qdrant==0.11.0` translation helpers on 19
  identical `MetadataFilters` inputs.
- **CLI**: `filter-witness list`, `filter-witness check`, and
  `filter-witness adapters` with live/model engines, JSON/CSV/Markdown output.
- **Reports**:
  - `reports/validation.json|csv|md`: 30/30 incorrect detected, 30/30
    controls clean (0 false alarms), 1/1 documented detected, 0 errors;
    774 candidate records and 0 reference-model disagreements;
  - `reports/adapter-discrepancies.json|md`: 15/15 shared-operator LlamaIndex
    filters disagree with verified witnesses; 4 capability gaps recorded;
  - `reports/corpus.json`: built-in pair manifest;
  - `reports/findings.md`: detailed evidence, prior-art mapping, limitations.
- **Retroactive gate (2026-12-28)**: `GATE.md`, `experiments/check_gate.py`,
  `reports/gate.json`, and `reports/evidence-sha256.json`; local measurable
  proposal criteria with unchanged thresholds, recomputed from evidence rows,
  pinned SHA-256 integrity, fail-closed on missing/tampered/malformed evidence.
  Result: 6/6 success criteria passed, 0/4 kill criteria triggered,
  `gate_passed=true`.
- **Tests**: 84 tests (80 offline unit/model/adapter/gate tests + 4 live engine
  tests), including gate freshness/tamper/fail-closed tests and a regression
  for Chroma 1.5.9 ephemeral metadata isolation.
- **CI**: `unit` job (ruff + gate freshness + offline tests) and `live` job
  (Qdrant `v1.21.0` service container, Chroma/adapters extras, live tests +
  full validation experiment).

### Notes

- No paid APIs, real models, model weights, GPUs, embeddings, or secrets used.
- Numeric int/float equality discrepancy overlaps open
  `run-llama/llama_index#23440`; all reported adapter discrepancies come from
  one real adapter pair and are not maintainer-confirmed.
- No upstream issues or PRs were filed automatically.
- The 30 incorrect translations are project-constructed; the 40
  independently-sourced-production-translation kill test was not run as
  written. The retroactive gate uses the local measurable criteria and does
  not claim that 40-source kill test was satisfied; see `GATE.md`.
