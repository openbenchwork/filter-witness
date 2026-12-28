# Gate — Filter Witness v0.1.0 (retroactive, 2026-12-28)

This is a retroactive gate under the protocol's **Note on earlier batches**.
The public v0.1.0 release existed before the gate protocol; this file records
the local measurable gate derived from the original proposal criteria and
checked-in reports, without weakening any local threshold. It is not a claim
that these criteria were pre-registered before the original release.

## Criteria source and derivation

Inputs inspected:

- `reports/validation.json` → its `criteria` block and 61 `results` rows
  (30 `incorrect`, 30 `control`, 1 `documented`).
- `reports/adapter-discrepancies.json` → its `criteria` block, 19 `translations`
  rows, and 15 `results` rows.
- `docs/methodology.md` ("Scoring and success criteria" snapshot table).
- `reports/findings.md` (§1 verdict table, §2–§5 evidence, §7 limitations).
- `README.md` snapshot and honesty notes.

Local thresholds were carried over unchanged:

| Gate criterion | Original local criteria retained |
|---|---|
| `S1-incorrect-translations-detected` | 30 deliberately incorrect translations, 30 detected, each with a verified isolated witness (`incorrect_total == 30`, `incorrect_detected == 30`, witnesses verified; `corpus_criteria` + README/findings). |
| `S2-controls-clean-zero-false-alarms` | 30 equivalent controls, 30 clean, 0 false alarms (`controls_total == 30`, `controls_clean == 30`, `false_alarms == 0`). |
| `S3-documented-mismatch-detected` | Documented `$not_contains` vs `match.except` pair detected 1/1 (`documented_total == 1`, `documented_detected == 1`); README/findings also require all three forced highlight records to differ. |
| `S4-real-adapter-evidence` | Real adapter discrepancies ≥ 2 (`two_or_more_real_adapter_discrepancies`), all discrepancy witnesses verified (`all_discrepancy_witnesses_verified`: verified count == discrepancy count), and capability gaps recorded (`capability_gaps_recorded`: capability gaps > 0). |
| `S5-zero-engine-verification-errors` | Zero engine/verification errors in built-in (`errors == 0`) and adapter (`zero_engine_errors`) evidence. |
| `S6-reference-model-agrees` | Reference model agrees with live Chroma and Qdrant on every checked pair (`reference_model_agrees`: all checks agree; snapshot 61/61 built-in + 15/15 adapter). |

Criteria were grouped only where noted (the adapter discrepancy, witness, and
capability-gap checks share `S4`) so the gate stays within 3–6 success
criteria; no threshold was relaxed or removed.

### What was excluded

- No success or kill criterion depends on external humans, maintainer
  acceptance, upstream issue/PR filing or merging, stars/downloads, demand, or
  third-party adoption. The reports state those were never claimed.
- **Original demand-side kill caveat:** the proposal's kill test "no real
  discrepancies across 40 independently sourced translation examples" was
  **not assembled as written** (`reports/findings.md` §1/§7). This gate does
  **not** claim that 40-source condition was satisfied. Its locally measurable
  zero-discrepancy core is applied to the evidence actually collected:
  checked-in real-adapter results (15 shared-operator translations from one
  LlamaIndex Chroma/Qdrant adapter pair), alongside the 60 constructed corpus
  pairs and 1 documented pair.

## Kill criteria (locally detectable)

| Kill ID | Trigger (fail gate) | Rationale |
|---|---|---|
| `K1-no-real-adapter-discrepancy` | `silent_discrepancies == 0` in checked-in real LlamaIndex adapter results. | Local measurable zero-real-discrepancy kill on the real adapter evidence; does not claim the unexecuted 40-source test. |
| `K2-core-corpus-failure` | Any incorrect translation not detected, any control false alarm, or documented mismatch not detected. | Core detection contract failure. |
| `K3-engine-or-reference-failure` | Any engine/verification error, reference-model disagreement, or missing reference check in built-in or adapter evidence. | Engine/verification errors and model disagreement are never passes. |
| `K4-evidence-integrity` | Evidence file missing/unreadable/malformed, schema mismatch, or SHA-256 mismatch against the pinned manifest. | Fail closed on missing or tampered evidence. |

## Evidence integrity and recomputation

`experiments/check_gate.py` recomputes every observed value directly from the
checked-in `results`/`translations` rows — it does not trust or copy the
precomputed `summary`/`criteria` blocks in the reports. It writes
`reports/gate.json` with:

- per success criterion `{id, description, threshold, observed, passed}`;
- per kill criterion `{id, description, observed, triggered}`;
- `all_success_passed`, `kill_triggered`, `gate_passed`;
- evidence SHA-256 digests (`reports/validation.json`,
  `reports/adapter-discrepancies.json`) and their pinned digests.

Pinned evidence SHA-256s live in `reports/evidence-sha256.json`. Any missing,
malformed, structurally inconsistent, or hash-mismatched evidence fails closed:
`evidence_ok=false`, all success criteria `passed=false`, `K4` triggered,
`gate_passed=false`, and the script exits non-zero. `--check` verifies that
`reports/gate.json` is fresh (equals recomputation) and passed without writing.

If evidence is deliberately regenerated with `experiments/run_validation.py`,
review the semantic changes, update `reports/evidence-sha256.json` with the new
digests, and regenerate `reports/gate.json` (`python experiments/check_gate.py`).

## Gate result (computed from pinned evidence)

Command: `python experiments/check_gate.py`

| ID | Threshold | Observed | Passed |
|---|---|---|---:|
| `S1-incorrect-translations-detected` | `incorrect_total == 30, incorrect_detected == 30, incorrect_witnesses_verified == 30` | 30/30 detected; 30/30 witnesses verified | true |
| `S2-controls-clean-zero-false-alarms` | `controls_total == 30, controls_clean == 30, false_alarms == 0` | 30/30 clean; 0 false alarms | true |
| `S3-documented-mismatch-detected` | `documented_total == 1, documented_detected == 1, highlights_differ == 3 of 3` | 1/1 detected; 3/3 highlights differ | true |
| `S4-real-adapter-evidence` | `silent_discrepancies >= 2, verified_discrepancies == silent_discrepancies, capability_gaps > 0` | 15 silent discrepancies; 15/15 witnesses verified; 4 capability gaps | true |
| `S5-zero-engine-verification-errors` | `built_in_errors == 0 and adapter_errors == 0` | 0 built-in errors; 0 adapter errors | true |
| `S6-reference-model-agrees` | all built-in and adapter rows have matching reference checks (61/61 + 15/15) | 61/61 built-in pairs agree; 15/15 adapter pairs agree | true |

| Kill ID | Observed | Triggered |
|---|---|---:|
| `K1-no-real-adapter-discrepancy` | 15 silent discrepancies across 15 shared-operator translations from 1 real adapter pair | false |
| `K2-core-corpus-failure` | 0 incorrect not detected; 0 control false alarms; 0 documented not detected | false |
| `K3-engine-or-reference-failure` | 0 errors; 0 reference disagreements; 0 missing reference checks | false |
| `K4-evidence-integrity` | ok: 2 evidence files match pinned sha256 and schema | false |

**`all_success_passed`: true · `kill_triggered`: false · `gate_passed`: true**

## Honesty caveats carried forward

- The 30 incorrect translations are project-constructed from documented/observed
  semantics; the 30 controls are equivalent by construction and verified on a
  bounded generated candidate domain (339 candidate checks), not a global
  equivalence proof.
- The 15 real adapter discrepancies all come from one adapter pair (LlamaIndex
  Chroma vs Qdrant); they are not independent libraries or maintainer
  confirmations except the numeric int/float case overlapping open
  `run-llama/llama_index#23440`. No upstream issue or PR was filed.
- Engine snapshot: Chroma 1.5.9, Qdrant 1.21.0, LlamaIndex Chroma 0.7.0 /
  Qdrant 0.11.0 / core 0.14.26. Results are pinned to these versions.
- The gate checks the checked-in live-engine evidence snapshot, not a fresh
  engine rerun on every commit; full live reproduction is in
  `experiments/run_validation.py` and the CI `live` job.
