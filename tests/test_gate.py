from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE_SCRIPT = ROOT / "experiments" / "check_gate.py"


def _load_gate_module():
    spec = importlib.util.spec_from_file_location("check_gate_under_test", GATE_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate = _load_gate_module()


def _copy_reports(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    reports = root / "reports"
    reports.mkdir(parents=True)
    for name in (
        "validation.json",
        "adapter-discrepancies.json",
        "evidence-sha256.json",
        "gate.json",
    ):
        shutil.copy2(ROOT / "reports" / name, reports / name)
    return root


def _repin(root: Path, *relative_paths: str) -> None:
    manifest_path = root / "reports/evidence-sha256.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for relative in relative_paths:
        digest = hashlib.sha256((root / relative).read_bytes()).hexdigest()
        manifest["files"][relative] = digest
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def test_checked_in_gate_json_is_fresh_and_passes():
    payload = gate.evaluate_gate(ROOT)
    saved = json.loads((ROOT / "reports/gate.json").read_text(encoding="utf-8"))
    assert payload == saved
    assert payload["evidence_ok"] is True
    assert payload["all_success_passed"] is True
    assert payload["kill_triggered"] is False
    assert payload["gate_passed"] is True
    assert len(payload["criteria"]) == 6
    assert all(item["passed"] for item in payload["criteria"])
    assert all(item["triggered"] is False for item in payload["kills"])

    criteria = {item["id"]: item for item in payload["criteria"]}
    assert (
        criteria["S1-incorrect-translations-detected"]["observed"]
        == "30/30 detected; 30/30 witnesses verified"
    )
    assert (
        criteria["S2-controls-clean-zero-false-alarms"]["observed"]
        == "30/30 clean; 0 false alarms"
    )
    assert (
        criteria["S3-documented-mismatch-detected"]["observed"]
        == "1/1 detected; 3/3 highlights differ"
    )
    assert (
        criteria["S4-real-adapter-evidence"]["observed"]
        == "15 silent discrepancies; 15/15 primary witnesses verified; 4 capability gaps"
    )
    assert (
        criteria["S5-zero-engine-verification-errors"]["observed"]
        == "0 built-in errors; 0 adapter errors"
    )
    assert (
        criteria["S6-reference-model-agrees"]["observed"]
        == "61/61 built-in pairs agree; 15/15 adapter pairs agree"
    )

    for relative in ("reports/validation.json", "reports/adapter-discrepancies.json"):
        expected = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
        record = saved["evidence"][relative]
        assert record["sha256"] == expected
        assert record["pinned_sha256"] == expected
        assert record["ok"] is True
    assert gate.main(["--repo-root", str(ROOT), "--check"]) == 0


def test_gate_recomputes_from_evidence_rows(tmp_path):
    root = _copy_reports(tmp_path)
    validation_path = root / "reports/validation.json"
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    for row in validation["results"]:
        if row["id"] == "inc-01-eq-array":
            row["status"] = "missed"
    # Leave the precomputed summary/criteria blocks untouched: the gate must
    # recompute observed values from result rows, not trust those blocks.
    validation_path.write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8")

    adapter_path = root / "reports/adapter-discrepancies.json"
    adapter = json.loads(adapter_path.read_text(encoding="utf-8"))
    for row in adapter["results"]:
        row["verdict"] = "equivalent"
        row["status"] = "equivalent"
    adapter_path.write_text(json.dumps(adapter, indent=2) + "\n", encoding="utf-8")
    _repin(root, "reports/validation.json", "reports/adapter-discrepancies.json")

    payload = gate.evaluate_gate(root)
    assert payload["evidence_ok"] is True
    criteria = {item["id"]: item for item in payload["criteria"]}
    assert criteria["S1-incorrect-translations-detected"]["passed"] is False
    assert criteria["S1-incorrect-translations-detected"]["observed"].startswith("29/30")
    assert criteria["S4-real-adapter-evidence"]["passed"] is False
    assert criteria["S4-real-adapter-evidence"]["observed"].startswith("0 silent discrepancies")
    kills = {item["id"]: item for item in payload["kills"]}
    assert kills["K1-no-real-adapter-discrepancy"]["triggered"] is True
    assert kills["K2-core-corpus-failure"]["triggered"] is True
    assert payload["all_success_passed"] is False
    assert payload["kill_triggered"] is True
    assert payload["gate_passed"] is False
    assert gate.main(["--repo-root", str(root), "--check"]) == 1
    assert gate.main(["--repo-root", str(root)]) == 1
    saved = json.loads((root / "reports/gate.json").read_text(encoding="utf-8"))
    assert saved["gate_passed"] is False


def test_tampered_evidence_fails_closed(tmp_path):
    root = _copy_reports(tmp_path)
    validation_path = root / "reports/validation.json"
    validation_path.write_bytes(validation_path.read_bytes() + b"\n")

    payload = gate.evaluate_gate(root)
    assert payload["evidence_ok"] is False
    assert payload["evidence_errors"]
    assert any("sha256 mismatch" in message for message in payload["evidence_errors"])
    assert payload["all_success_passed"] is False
    assert payload["kill_triggered"] is True
    assert payload["gate_passed"] is False
    assert all(
        item["passed"] is False and item["observed"] is None for item in payload["criteria"]
    )
    k4 = [item for item in payload["kills"] if item["id"] == "K4-evidence-integrity"][0]
    assert k4["triggered"] is True
    assert gate.main(["--repo-root", str(root)]) == 1
    assert gate.main(["--repo-root", str(root), "--check"]) == 1


def test_missing_and_malformed_evidence_fail_closed(tmp_path):
    missing = _copy_reports(tmp_path / "missing")
    (missing / "reports/validation.json").unlink()
    missing_payload = gate.evaluate_gate(missing)
    assert missing_payload["evidence_ok"] is False
    assert any("missing evidence file" in message for message in missing_payload["evidence_errors"])
    assert missing_payload["all_success_passed"] is False
    assert missing_payload["kill_triggered"] is True
    assert missing_payload["gate_passed"] is False
    assert gate.main(["--repo-root", str(missing)]) == 1

    malformed = _copy_reports(tmp_path / "malformed")
    bad = malformed / "reports/adapter-discrepancies.json"
    bad.write_text("{not valid json\n", encoding="utf-8")
    _repin(malformed, "reports/adapter-discrepancies.json")
    malformed_payload = gate.evaluate_gate(malformed)
    assert malformed_payload["evidence_ok"] is False
    assert any(
        "malformed evidence JSON" in message for message in malformed_payload["evidence_errors"]
    )
    assert malformed_payload["all_success_passed"] is False
    assert malformed_payload["kill_triggered"] is True
    assert malformed_payload["gate_passed"] is False
    assert all(not item["passed"] for item in malformed_payload["criteria"])
    assert gate.main(["--repo-root", str(malformed)]) == 1
