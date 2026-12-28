# AGENTS.md — filter-witness

## Project

Counterexample checker for Chroma ↔ Qdrant metadata filter translations. It
accepts paired native filters, generates minimal metadata records, and verifies
eligibility differences against real Chroma and Qdrant engines.

Public repo: `openbenchwork/filter-witness` (Apache-2.0).

## Rules

- Work only in this repo; do not touch other projects or workspace-level docs.
- No paid APIs, real models, model weights, GPUs, embeddings, or secrets. Use
  loopback-local engines and tiny synthetic vectors only.
- One engine check at a time; isolated collections per evaluation; never touch
  port 8787 or other host services. Qdrant default is `127.0.0.1:16333`
  (`qdrant/qdrant:v1.21.0`); override with `FILTER_WITNESS_QDRANT_URL`.
- Keep the reference model (`semantics.py`) in sync with observed engine
  behavior; any semantic change must be checked against live engines.
- **Do not remove Chroma's fresh-system isolation** in `ChromaEngine.eligible()`:
  Chroma 1.5.9 leaked metadata between rapidly created/deleted collections on a
  shared ephemeral system; every evaluation clears the shared cache and uses a
  new `EphemeralClient`, guarded by a live regression test.
- Do not silently relax validation or expected outcomes. Clean controls and
  missed wrong translations must fail validation; engine/verification errors
  are never passes.
- Keep witnesses minimal and verified in isolation; display logical witness
  metadata without the reserved Chroma padding key (`__fw_pad`).
- No automatic upstream issue/PR filing. Reports in `reports/` are for human
  review; distinguish constructed corpus, known prior-art reproductions
  (e.g., llama_index#23440), new-to-searched-evidence adapter findings, and
  unexecuted criteria.
- Regenerate checked-in reports with `experiments/run_validation.py` after code
  or corpus changes; keep docs/findings numbers consistent with the reports.
- Keep the retroactive gate honest: `experiments/check_gate.py` recomputes all
  observed values from evidence rows, verifies pinned SHA-256s in
  `reports/evidence-sha256.json`, and fails closed on missing/tampered evidence.
  Do not weaken `GATE.md` thresholds. After intentionally regenerating reports,
  review semantic changes, update the SHA-256 pins, and regenerate
  `reports/gate.json`.

## Pinned snapshot (2026-12-27)

- Chroma `1.5.9` (`chromadb==1.5.9`)
- Qdrant `1.21.0` (`qdrant/qdrant:v1.21.0`)
- LlamaIndex adapters: `llama-index-core==0.14.26`,
  `llama-index-vector-stores-chroma==0.7.0`,
  `llama-index-vector-stores-qdrant==0.11.0`, `qdrant-client==1.21.0`
- Python 3.12.13, pytest 9.2.0, ruff 0.17.8

## Commands

```bash
uv sync --extra dev --extra engines --extra adapters
uv run ruff check .
uv run python experiments/check_gate.py --check   # gate freshness + evidence integrity
uv run pytest -q -m "not live"     # offline unit/model/adapter/gate tests

docker run -d --rm --name fw-qdrant -p 127.0.0.1:16333:6333 qdrant/qdrant:v1.21.0
FILTER_WITNESS_QDRANT_URL=http://127.0.0.1:16333 uv run pytest -q -m live
FILTER_WITNESS_QDRANT_URL=http://127.0.0.1:16333 \
  uv run python experiments/run_validation.py \
  --qdrant-url http://127.0.0.1:16333 --output-dir reports

uv run filter-witness list
uv run filter-witness check --engines live --qdrant-url http://127.0.0.1:16333
uv run filter-witness adapters --engines live --qdrant-url http://127.0.0.1:16333
```

## Layout

- `src/filter_witness/models.py` — FilterPair, Candidate, canonical JSON
- `src/filter_witness/filters.py` — validation and literal scanning
- `src/filter_witness/semantics.py` — pure-Python reference semantics
- `src/filter_witness/candidates.py` — minimal-first candidate generation
- `src/filter_witness/engines.py` — Chroma, Qdrant REST, reference engines
- `src/filter_witness/checker.py` — pair evaluation and witness verification
- `src/filter_witness/corpus.py` — 30 wrong translations, 30 controls, documented pair
- `src/filter_witness/adapters.py` — real LlamaIndex translator experiment
- `src/filter_witness/reporting.py` — summaries and JSON/CSV/Markdown export
- `src/filter_witness/cli.py` — `filter-witness list|check|adapters`
- `experiments/run_validation.py` — full live validation + reports
- `experiments/check_gate.py` — retroactive gate recomputation + fail-closed evidence integrity
- `GATE.md` — retroactive gate criteria, thresholds, derivation, result
- `reports/` — validation matrix, adapter discrepancies, corpus, findings, `gate.json`, `evidence-sha256.json`
- `docs/methodology.md` — semantics, candidate ordering, isolation, limits
- `tests/` — 80 offline tests (incl. 4 gate tests) + 4 live tests
