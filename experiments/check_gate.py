#!/usr/bin/env python3
"""Recompute the Filter Witness retro-gate from checked-in evidence rows.

Reads:
  reports/validation.json
  reports/adapter-discrepancies.json
  reports/evidence-sha256.json   (pinned SHA-256 integrity manifest)

Writes:
  reports/gate.json

Every observed gate value is recomputed from the `results` / `translations`
rows in the checked-in evidence. Summary and criteria blocks in those files are
not trusted as gate inputs. Missing, malformed, or hash-mismatched evidence
fails closed: the gate is false and the command exits non-zero.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ERROR_STATUSES = {"engine_error", "verification_error", "invalid_filter", "error"}
EVIDENCE_PATHS = (
    "reports/validation.json",
    "reports/adapter-discrepancies.json",
)
MANIFEST_PATH = "reports/evidence-sha256.json"
DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]

SUCCESS_DEFS: tuple[dict[str, str], ...] = (
    {
        "id": "S1-incorrect-translations-detected",
        "description": (
            "All 30 deliberately incorrect Chroma/Qdrant translations are detected "
            "with primary witnesses verified in isolation against both live engines."
        ),
        "threshold": (
            "incorrect_total == 30, incorrect_detected == 30, "
            "incorrect_witnesses_verified == 30"
        ),
    },
    {
        "id": "S2-controls-clean-zero-false-alarms",
        "description": (
            "The 30 equivalent controls stay clean with zero false alarms."
        ),
        "threshold": (
            "controls_total == 30, controls_clean == 30, false_alarms == 0"
        ),
    },
    {
        "id": "S3-documented-mismatch-detected",
        "description": (
            "The documented Chroma $not_contains vs Qdrant match.except mismatch is "
            "detected and all three forced highlight records differ on live engines."
        ),
        "threshold": (
            "documented_total == 1, documented_detected == 1, "
            "highlights_differ == 3 of 3"
        ),
    },
    {
        "id": "S4-real-adapter-evidence",
        "description": (
            "Real LlamaIndex Chroma/Qdrant adapter evidence shows at least two "
            "silent semantic discrepancies with all discrepancy witnesses verified, "
            "and adapter capability gaps are recorded."
        ),
        "threshold": (
            "silent_discrepancies >= 2, verified_discrepancies == "
            "silent_discrepancies, capability_gaps > 0"
        ),
    },
    {
        "id": "S5-zero-engine-verification-errors",
        "description": (
            "Zero engine, verification, or invalid-filter errors are observed in "
            "checked-in built-in and adapter evidence."
        ),
        "threshold": "built_in_errors == 0 and adapter_errors == 0",
    },
    {
        "id": "S6-reference-model-agrees",
        "description": (
            "The pure-Python reference model agrees with both live engines on every "
            "checked-in built-in and adapter pair."
        ),
        "threshold": (
            "all built-in and adapter result rows have a reference check and "
            "chroma_agrees == true and qdrant_agrees == true (61/61 + 15/15 in snapshot)"
        ),
    },
)

KILL_DEFS: tuple[dict[str, str], ...] = (
    {
        "id": "K1-no-real-adapter-discrepancy",
        "description": (
            "No silent semantic discrepancy is observed in checked-in real "
            "LlamaIndex Chroma/Qdrant adapter results. This is the local measurable "
            "zero-discrepancy form of the proposal kill test; the original 40 "
            "independently sourced examples were not assembled as written."
        ),
    },
    {
        "id": "K2-core-corpus-failure",
        "description": (
            "The core corpus contract fails: any deliberately incorrect translation "
            "is not detected, any equivalent control produces a false alarm, or the "
            "documented mismatch is not detected."
        ),
    },
    {
        "id": "K3-engine-or-reference-failure",
        "description": (
            "Any engine/verification error, reference-model disagreement, or missing "
            "reference check is observed in checked-in built-in or adapter evidence."
        ),
    },
    {
        "id": "K4-evidence-integrity",
        "description": (
            "Checked-in evidence is missing, malformed, or does not match the pinned "
            "SHA-256 manifest; any integrity failure triggers the gate (fail closed)."
        ),
    },
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _success(defn: dict[str, str], observed: Any, passed: bool) -> dict[str, Any]:
    return {
        "id": defn["id"],
        "description": defn["description"],
        "threshold": defn["threshold"],
        "observed": observed,
        "passed": bool(passed),
    }


def _kill(defn: dict[str, str], observed: Any, triggered: bool) -> dict[str, Any]:
    return {
        "id": defn["id"],
        "description": defn["description"],
        "observed": observed,
        "triggered": bool(triggered),
    }


def _fail_closed_payload(
    evidence: dict[str, Any],
    evidence_errors: list[str],
) -> dict[str, Any]:
    criteria = [_success(defn, None, False) for defn in SUCCESS_DEFS]
    kills = []
    for defn in KILL_DEFS:
        if defn["id"] == "K4-evidence-integrity":
            kills.append(_kill(defn, "; ".join(evidence_errors), True))
        else:
            kills.append(_kill(defn, None, False))
    return {
        "schema_version": 1,
        "gate_definition": "GATE.md",
        "evidence": evidence,
        "evidence_ok": False,
        "evidence_errors": evidence_errors,
        "criteria": criteria,
        "kills": kills,
        "all_success_passed": False,
        "kill_triggered": True,
        "gate_passed": False,
    }


def _load_evidence_checked(
    repo_root: Path,
) -> tuple[dict[str, Any], dict[str, Any], list[str], dict[str, Any]]:
    evidence: dict[str, Any] = {}
    loaded: dict[str, Any] = {}
    errors: list[str] = []

    manifest_file = repo_root / MANIFEST_PATH
    pinned_files: dict[str, str] = {}
    if not manifest_file.is_file():
        errors.append(f"missing evidence manifest: {MANIFEST_PATH}")
    else:
        try:
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
                raise ValueError("manifest must contain a 'files' object")
            if manifest.get("algorithm") != "sha256":
                raise ValueError("manifest algorithm must be 'sha256'")
            pinned_files = {
                str(key): str(value) for key, value in manifest["files"].items()
            }
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"malformed evidence manifest {MANIFEST_PATH}: {exc}")

    for relative in EVIDENCE_PATHS:
        path = repo_root / relative
        pinned = pinned_files.get(relative)
        record: dict[str, Any] = {
            "sha256": None,
            "pinned_sha256": pinned,
            "ok": False,
        }
        evidence[relative] = record
        if not path.is_file():
            errors.append(f"missing evidence file: {relative}")
            continue
        try:
            actual = _sha256(path)
        except OSError as exc:
            errors.append(f"unreadable evidence file {relative}: {exc}")
            continue
        record["sha256"] = actual
        if pinned is None:
            errors.append(f"no pinned sha256 for {relative} in {MANIFEST_PATH}")
            continue
        if actual != pinned:
            errors.append(
                f"sha256 mismatch for {relative}: actual {actual} != pinned {pinned}"
            )
            continue
        record["ok"] = True
        try:
            loaded[relative] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"malformed evidence JSON {relative}: {exc}")

    return evidence, loaded, errors, pinned_files


def _validate_structure(
    validation: dict[str, Any], adapter: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    validation_rows = validation.get("results")
    if not isinstance(validation_rows, list):
        errors.append("reports/validation.json: 'results' must be a list")
        return errors
    adapter_results = adapter.get("results")
    if not isinstance(adapter_results, list):
        errors.append("reports/adapter-discrepancies.json: 'results' must be a list")
        return errors
    translations = adapter.get("translations")
    if not isinstance(translations, list):
        errors.append("reports/adapter-discrepancies.json: 'translations' must be a list")
        return errors

    validation_ids = [row.get("id") for row in validation_rows if isinstance(row, dict)]
    if len(validation_ids) != len(validation_rows) or len(set(validation_ids)) != len(validation_ids):
        errors.append("reports/validation.json: result rows must be objects with unique ids")
    for row in validation_rows:
        if not isinstance(row, dict):
            errors.append("reports/validation.json: non-object result row")
            continue
        missing = {"id", "category", "status", "verdict"} - set(row)
        if missing:
            errors.append(
                f"reports/validation.json: result row {row.get('id')} missing keys {sorted(missing)}"
            )

    translation_ids = [row.get("id") for row in translations if isinstance(row, dict)]
    if len(translation_ids) != len(translations) or len(set(translation_ids)) != len(translation_ids):
        errors.append(
            "reports/adapter-discrepancies.json: translation rows must be objects with unique ids"
        )
    translated_ids: list[str] = []
    for row in translations:
        if not isinstance(row, dict):
            errors.append("reports/adapter-discrepancies.json: non-object translation row")
            continue
        if not {"id", "source_filter", "destination_filter"} <= set(row):
            errors.append(
                f"reports/adapter-discrepancies.json: translation row {row.get('id')} missing filter keys"
            )
            continue
        has_source = row.get("source_filter") is not None
        has_destination = row.get("destination_filter") is not None
        if has_source and has_destination:
            translated_ids.append(row["id"])
        elif not (row.get("source_error") or row.get("destination_error")):
            errors.append(
                f"reports/adapter-discrepancies.json: capability-gap row {row.get('id')} has no error"
            )

    result_ids = [row.get("id") for row in adapter_results if isinstance(row, dict)]
    if len(result_ids) != len(adapter_results) or len(set(result_ids)) != len(result_ids):
        errors.append("reports/adapter-discrepancies.json: result rows must be objects with unique ids")
    elif set(result_ids) != set(translated_ids):
        errors.append(
            "reports/adapter-discrepancies.json: result ids do not match both-translated translation ids"
        )
    for row in adapter_results:
        if not isinstance(row, dict):
            errors.append("reports/adapter-discrepancies.json: non-object result row")
            continue
        missing = {"id", "status", "verdict"} - set(row)
        if missing:
            errors.append(
                f"reports/adapter-discrepancies.json: result row {row.get('id')} missing keys {sorted(missing)}"
            )
    return errors


def _reference_stats(rows: list[dict[str, Any]]) -> tuple[int, int, int, int]:
    checked = 0
    agreed = 0
    disagreements = 0
    missing = 0
    for row in rows:
        check = row.get("reference_check")
        if not isinstance(check, dict) or "skipped" in check:
            missing += 1
            continue
        checked += 1
        if check.get("chroma_agrees") is True and check.get("qdrant_agrees") is True:
            agreed += 1
        else:
            disagreements += 1
    return checked, agreed, disagreements, missing


def evaluate_gate(repo_root: Path | str = DEFAULT_REPO_ROOT) -> dict[str, Any]:
    root = Path(repo_root)
    evidence, loaded, errors, _ = _load_evidence_checked(root)
    if errors:
        return _fail_closed_payload(evidence, errors)

    validation = loaded["reports/validation.json"]
    adapter = loaded["reports/adapter-discrepancies.json"]
    if not isinstance(validation, dict) or not isinstance(adapter, dict):
        return _fail_closed_payload(
            evidence,
            ["evidence JSON root must be an object in both evidence files"],
        )
    structure_errors = _validate_structure(validation, adapter)
    if structure_errors:
        return _fail_closed_payload(evidence, structure_errors)

    validation_rows: list[dict[str, Any]] = validation["results"]
    adapter_results: list[dict[str, Any]] = adapter["results"]
    translations: list[dict[str, Any]] = adapter["translations"]

    incorrect = [row for row in validation_rows if row.get("category") == "incorrect"]
    controls = [row for row in validation_rows if row.get("category") == "control"]
    documented = [row for row in validation_rows if row.get("category") == "documented"]

    incorrect_total = len(incorrect)
    incorrect_detected = sum(1 for row in incorrect if row.get("status") == "detected")
    incorrect_verified = sum(
        1
        for row in incorrect
        if row.get("status") == "detected"
        and (row.get("primary_witness") or {}).get("verified") is True
    )
    incorrect_missed = incorrect_total - incorrect_detected

    controls_total = len(controls)
    controls_clean = sum(1 for row in controls if row.get("status") == "clean")
    false_alarms = sum(1 for row in controls if row.get("status") == "false_alarm")

    documented_total = len(documented)
    documented_detected = sum(1 for row in documented if row.get("status") == "detected")
    documented_missed = documented_total - documented_detected
    highlight_rows = [
        highlight
        for row in documented
        for highlight in (row.get("highlights") or [])
        if isinstance(highlight, dict)
    ]
    highlights_total = len(highlight_rows)
    highlights_differ = sum(1 for highlight in highlight_rows if highlight.get("differs") is True)

    errors_builtin = sum(
        1
        for row in validation_rows
        if row.get("status") in ERROR_STATUSES or bool(row.get("error"))
    )
    errors_adapter = sum(
        1
        for row in adapter_results
        if row.get("status") in ERROR_STATUSES or bool(row.get("error"))
    )
    errors_total = errors_builtin + errors_adapter

    builtin_checked, builtin_agreed, builtin_disagree, builtin_missing = _reference_stats(
        validation_rows
    )
    adapter_checked, adapter_agreed, adapter_disagree, adapter_missing = _reference_stats(
        adapter_results
    )
    reference_disagreements = builtin_disagree + adapter_disagree
    reference_missing = builtin_missing + adapter_missing

    translated = [
        row
        for row in translations
        if row.get("source_filter") is not None and row.get("destination_filter") is not None
    ]
    capability_gaps = len(translations) - len(translated)
    adapter_pairs = {
        (row.get("source_translator"), row.get("destination_translator"))
        for row in translated
    }
    discrepancies = [
        row for row in adapter_results if row.get("verdict") == "different"
    ]
    verified_discrepancies = [
        row
        for row in discrepancies
        if (row.get("primary_witness") or {}).get("verified") is True
    ]

    s1_passed = (
        incorrect_total == 30
        and incorrect_detected == 30
        and incorrect_verified == 30
    )
    s2_passed = (
        controls_total == 30 and controls_clean == 30 and false_alarms == 0
    )
    s3_passed = (
        documented_total == 1
        and documented_detected == 1
        and highlights_total == 3
        and highlights_differ == 3
    )
    s4_passed = (
        len(discrepancies) >= 2
        and len(verified_discrepancies) == len(discrepancies)
        and capability_gaps > 0
    )
    s5_passed = errors_builtin == 0 and errors_adapter == 0
    s6_passed = (
        len(validation_rows) > 0
        and builtin_checked == len(validation_rows)
        and builtin_agreed == builtin_checked
        and builtin_disagree == 0
        and builtin_missing == 0
        and len(adapter_results) > 0
        and adapter_checked == len(adapter_results)
        and adapter_agreed == adapter_checked
        and adapter_disagree == 0
        and adapter_missing == 0
    )

    criteria = [
        _success(
            SUCCESS_DEFS[0],
            (
                f"{incorrect_detected}/{incorrect_total} detected; "
                f"{incorrect_verified}/{incorrect_total} witnesses verified"
            ),
            s1_passed,
        ),
        _success(
            SUCCESS_DEFS[1],
            f"{controls_clean}/{controls_total} clean; {false_alarms} false alarms",
            s2_passed,
        ),
        _success(
            SUCCESS_DEFS[2],
            (
                f"{documented_detected}/{documented_total} detected; "
                f"{highlights_differ}/{highlights_total} highlights differ"
            ),
            s3_passed,
        ),
        _success(
            SUCCESS_DEFS[3],
            (
                f"{len(discrepancies)} silent discrepancies; "
                f"{len(verified_discrepancies)}/{len(discrepancies)} primary witnesses verified; "
                f"{capability_gaps} capability gaps"
            ),
            s4_passed,
        ),
        _success(
            SUCCESS_DEFS[4],
            f"{errors_builtin} built-in errors; {errors_adapter} adapter errors",
            s5_passed,
        ),
        _success(
            SUCCESS_DEFS[5],
            (
                f"{builtin_agreed}/{len(validation_rows)} built-in pairs agree; "
                f"{adapter_agreed}/{len(adapter_results)} adapter pairs agree"
            ),
            s6_passed,
        ),
    ]

    k1_triggered = len(discrepancies) == 0
    k2_triggered = (
        incorrect_missed > 0 or false_alarms > 0 or documented_missed > 0
    )
    k3_triggered = (
        errors_total > 0
        or reference_disagreements > 0
        or reference_missing > 0
    )
    k4_triggered = False
    kills = [
        _kill(
            KILL_DEFS[0],
            (
                f"{len(discrepancies)} silent discrepancies across "
                f"{len(translated)} shared-operator translations from "
                f"{len(adapter_pairs)} real adapter pair(s)"
            ),
            k1_triggered,
        ),
        _kill(
            KILL_DEFS[1],
            (
                f"{incorrect_missed} incorrect not detected; "
                f"{false_alarms} control false alarms; "
                f"{documented_missed} documented not detected"
            ),
            k2_triggered,
        ),
        _kill(
            KILL_DEFS[2],
            (
                f"{errors_total} errors; {reference_disagreements} reference disagreements; "
                f"{reference_missing} missing reference checks"
            ),
            k3_triggered,
        ),
        _kill(
            KILL_DEFS[3],
            f"ok: {len(EVIDENCE_PATHS)} evidence files match pinned sha256 and schema",
            k4_triggered,
        ),
    ]

    all_success_passed = all(item["passed"] for item in criteria)
    kill_triggered = any(item["triggered"] for item in kills)
    gate_passed = all_success_passed and not kill_triggered
    return {
        "schema_version": 1,
        "gate_definition": "GATE.md",
        "evidence": evidence,
        "evidence_ok": True,
        "evidence_errors": [],
        "criteria": criteria,
        "kills": kills,
        "all_success_passed": all_success_passed,
        "kill_triggered": kill_triggered,
        "gate_passed": gate_passed,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        default=str(DEFAULT_REPO_ROOT),
        help="Repository root containing reports/",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Gate JSON output path (default: <repo-root>/reports/gate.json)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Do not write; verify reports/gate.json is fresh and gate_passed is true",
    )
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root)
    output_path = (
        Path(args.output) if args.output is not None else repo_root / "reports/gate.json"
    )
    payload = evaluate_gate(repo_root)

    if args.check:
        if not output_path.is_file():
            print(f"error: gate output missing: {output_path}", file=sys.stderr)
            return 1
        try:
            saved = json.loads(output_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"error: cannot read gate output {output_path}: {exc}", file=sys.stderr)
            return 1
        if saved != payload:
            print(
                f"error: gate output is stale or differs from recomputation: {output_path}",
                file=sys.stderr,
            )
            return 1
        if not payload["gate_passed"]:
            print(
                "error: gate did not pass: "
                + json.dumps(
                    {
                        "all_success_passed": payload["all_success_passed"],
                        "kill_triggered": payload["kill_triggered"],
                        "evidence_ok": payload["evidence_ok"],
                    }
                ),
                file=sys.stderr,
            )
            return 1
        print("gate check passed: reports/gate.json is fresh and gate_passed=true")
        return 0

    _write_json(output_path, payload)
    print(
        json.dumps(
            {
                "gate_passed": payload["gate_passed"],
                "all_success_passed": payload["all_success_passed"],
                "kill_triggered": payload["kill_triggered"],
                "evidence_ok": payload["evidence_ok"],
                "output": str(output_path),
            },
            indent=2,
        )
    )
    return 0 if payload["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
