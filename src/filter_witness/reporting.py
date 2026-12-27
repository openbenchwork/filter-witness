"""Summaries and JSON/CSV/Markdown report export for Filter Witness."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

ERROR_STATUSES = {"engine_error", "verification_error", "invalid_filter", "error"}


def summarize_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    by_status = Counter(result["status"] for result in results)
    by_category: dict[str, Any] = {}
    for category in sorted({result["category"] for result in results}):
        subset = [result for result in results if result["category"] == category]
        status_counts = Counter(result["status"] for result in subset)
        verdict_counts = Counter(result["verdict"] for result in subset)
        by_category[category] = {
            "total": len(subset),
            "by_status": dict(sorted(status_counts.items())),
            "by_verdict": dict(sorted(verdict_counts.items())),
            "detected": sum(1 for result in subset if result["status"] == "detected"),
            "clean": sum(1 for result in subset if result["status"] == "clean"),
            "missed": sum(1 for result in subset if result["status"] == "missed"),
            "false_alarms": sum(1 for result in subset if result["status"] == "false_alarm"),
            "errors": sum(1 for result in subset if result["status"] in ERROR_STATUSES),
            "witnesses_verified": sum(
                1
                for result in subset
                if (result.get("primary_witness") or {}).get("verified") is True
            ),
            "candidates_tested": sum(result.get("candidates_tested", 0) or 0 for result in subset),
        }
    return {
        "total": len(results),
        "by_status": dict(sorted(by_status.items())),
        "by_category": by_category,
        "errors": sum(1 for result in results if result["status"] in ERROR_STATUSES),
        "candidates_tested": sum(result.get("candidates_tested", 0) or 0 for result in results),
    }


def corpus_criteria(results: list[dict[str, Any]]) -> dict[str, Any]:
    incorrect = [result for result in results if result["category"] == "incorrect"]
    controls = [result for result in results if result["category"] == "control"]
    documented = [result for result in results if result["category"] == "documented"]
    reference_checks = [
        result["reference_check"]
        for result in results
        if isinstance(result.get("reference_check"), dict)
        and "skipped" not in result["reference_check"]
    ]
    reference_ok = all(
        check.get("chroma_agrees") is True and check.get("qdrant_agrees") is True
        for check in reference_checks
    )
    errors = [
        result["id"]
        for result in results
        if result["status"] in ERROR_STATUSES or result["status"] in ("missed", "false_alarm")
    ]
    criteria = {
        "incorrect_total": len(incorrect),
        "incorrect_detected": sum(1 for result in incorrect if result["status"] == "detected"),
        "controls_total": len(controls),
        "controls_clean": sum(1 for result in controls if result["status"] == "clean"),
        "false_alarms": sum(1 for result in controls if result["status"] == "false_alarm"),
        "documented_total": len(documented),
        "documented_detected": sum(
            1 for result in documented if result["status"] == "detected"
        ),
        "reference_model_checks": len(reference_checks),
        "reference_model_agrees": reference_ok,
        "errors": sum(1 for result in results if result["status"] in ERROR_STATUSES),
        "unmet_ids": errors,
    }
    criteria["success"] = (
        criteria["incorrect_total"] == 30
        and criteria["incorrect_detected"] == 30
        and criteria["controls_total"] == 30
        and criteria["controls_clean"] == 30
        and criteria["false_alarms"] == 0
        and criteria["errors"] == 0
        and reference_ok
    )
    return criteria


def adapter_summary(
    translations: list[dict[str, Any]], results: list[dict[str, Any]]
) -> dict[str, Any]:
    results_by_id = {result["id"]: result for result in results}
    both_translated: list[dict[str, Any]] = []
    capability_gaps: list[dict[str, Any]] = []
    discrepancies: list[dict[str, Any]] = []
    compatible: list[dict[str, Any]] = []
    outcomes: list[dict[str, Any]] = []
    for item in translations:
        item_id = item["id"]
        if item["source_filter"] is None or item["destination_filter"] is None:
            if item["source_error"] and item["destination_error"]:
                gap = "both_unsupported"
            elif item["source_error"]:
                gap = "chroma_unsupported"
            else:
                gap = "qdrant_unsupported"
            entry = {
                "id": item_id,
                "title": item["title"],
                "outcome": gap,
                "source_error": item["source_error"],
                "destination_error": item["destination_error"],
            }
            capability_gaps.append(entry)
            outcomes.append(entry)
            continue
        both_translated.append(item)
        result = results_by_id.get(item_id)
        if result is None:
            entry = {
                "id": item_id,
                "title": item["title"],
                "outcome": "not_checked",
            }
            outcomes.append(entry)
            continue
        entry = {
            "id": item_id,
            "title": item["title"],
            "outcome": result["verdict"],
            "status": result["status"],
            "difference_count": result.get("difference_count"),
            "candidates_tested": result.get("candidates_tested"),
            "primary_witness": result.get("primary_witness"),
            "source_filter": item["source_filter"],
            "destination_filter": item["destination_filter"],
        }
        outcomes.append(entry)
        if result["verdict"] == "different":
            discrepancies.append(entry)
        elif result["verdict"] == "equivalent":
            compatible.append(entry)
    errors = sum(1 for result in results if result["status"] in ERROR_STATUSES)
    return {
        "total_cases": len(translations),
        "both_translated": len(both_translated),
        "silent_discrepancies": len(discrepancies),
        "compatible": len(compatible),
        "capability_gaps": len(capability_gaps),
        "chroma_unsupported": sum(1 for gap in capability_gaps if gap["outcome"] == "chroma_unsupported"),
        "both_unsupported": sum(1 for gap in capability_gaps if gap["outcome"] == "both_unsupported"),
        "engine_errors": errors,
        "witnesses_verified": sum(
            1
            for result in results
            if (result.get("primary_witness") or {}).get("verified") is True
        ),
        "discrepancy_ids": [item["id"] for item in discrepancies],
        "capability_gap_ids": [gap["id"] for gap in capability_gaps],
        "success": len(discrepancies) >= 2 and errors == 0,
        "outcomes": outcomes,
    }


def _cell(value: Any, limit: int | None = None) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    value = value.replace("\n", " ").replace("|", "\\|")
    if limit is not None and len(value) > limit:
        value = value[:limit] + "..."
    return value


def _write_json(path: Path | str, payload: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def export_validation(
    payload: dict[str, Any],
    *,
    json_path: Path | str | None = None,
    csv_path: Path | str | None = None,
    md_path: Path | str | None = None,
) -> None:
    if json_path is not None:
        _write_json(json_path, payload)
    results = payload.get("results", [])
    if csv_path is not None:
        target = Path(csv_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "id",
                    "category",
                    "title",
                    "tags",
                    "expected",
                    "verdict",
                    "status",
                    "candidates_tested",
                    "source_eligible_count",
                    "destination_eligible_count",
                    "difference_count",
                    "primary_witness_json",
                    "source_engine_version",
                    "destination_engine_version",
                    "duration_s",
                    "error",
                ]
            )
            for result in results:
                witness = result.get("primary_witness") or {}
                writer.writerow(
                    [
                        result["id"],
                        result["category"],
                        result["title"],
                        ";".join(result.get("tags", [])),
                        result.get("expected"),
                        result.get("verdict"),
                        result.get("status"),
                        result.get("candidates_tested"),
                        result.get("source_eligible_count"),
                        result.get("destination_eligible_count"),
                        result.get("difference_count"),
                        json.dumps(witness.get("metadata"), ensure_ascii=False, sort_keys=True)
                        if witness
                        else "",
                        (result.get("source_engine") or {}).get("version"),
                        (result.get("destination_engine") or {}).get("version"),
                        result.get("duration_s"),
                        result.get("error"),
                    ]
                )
    if md_path is not None:
        target = Path(md_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(format_validation_markdown(payload), encoding="utf-8")


def format_validation_markdown(payload: dict[str, Any]) -> str:
    summary = payload.get("summary", {})
    criteria = payload.get("criteria", {})
    engines = payload.get("engines", {})
    lines = [
        "# Filter Witness validation matrix",
        "",
        f"Generated: {payload.get('generated_at', '')}  ",
        f"Engines: Chroma {engines.get('chroma', {}).get('version', '?')}, "
        f"Qdrant {engines.get('qdrant', {}).get('version', '?')}  ",
        f"Scenarios: {summary.get('total', 0)}  ",
        f"Candidates evaluated: {summary.get('candidates_tested', 0)}",
        "",
        "## Success criteria",
        "",
        "| Criterion | Result |",
        "|---|---|",
        f"| Deliberately incorrect translations detected | {criteria.get('incorrect_detected', 0)} / {criteria.get('incorrect_total', 0)} |",
        f"| Equivalent controls clean (zero false alarms) | {criteria.get('controls_clean', 0)} / {criteria.get('controls_total', 0)} (false alarms: {criteria.get('false_alarms', 0)}) |",
        f"| Documented semantics mismatch verified | {criteria.get('documented_detected', 0)} / {criteria.get('documented_total', 0)} |",
        f"| Reference model agrees with live engines | {criteria.get('reference_model_agrees')} ({criteria.get('reference_model_checks', 0)} pair checks) |",
        f"| Engine / verification errors | {criteria.get('errors', 0)} |",
        "",
        "## Results by category",
        "",
        "| Category | Total | Detected | Clean | Missed | False alarms | Errors |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for category, stats in summary.get("by_category", {}).items():
        lines.append(
            f"| {category} | {stats['total']} | {stats['detected']} | {stats['clean']} | "
            f"{stats['missed']} | {stats['false_alarms']} | {stats['errors']} |"
        )
    lines.extend(
        [
            "",
            "## Per-scenario evidence",
            "",
            "| ID | Category | Expected | Verdict | Status | Candidates | Difference | Minimal witness |",
            "|---|---|---|---|---|---:|---:|---|",
        ]
    )
    for result in payload.get("results", []):
        witness = result.get("primary_witness")
        witness_text = ""
        if witness:
            witness_text = json.dumps(witness.get("metadata"), ensure_ascii=False, sort_keys=True)
            witness_text += (
                f" (Chroma={witness.get('isolated_source_eligible')}, "
                f"Qdrant={witness.get('isolated_destination_eligible')})"
            )
        lines.append(
            f"| {result['id']} | {result['category']} | {result.get('expected') or ''} | "
            f"{result.get('verdict')} | {result.get('status')} | "
            f"{result.get('candidates_tested', 0)} | {result.get('difference_count', 0)} | "
            f"{_cell(witness_text, 180)} |"
        )
    lines.append("")
    return "\n".join(lines)


def export_adapter_report(
    payload: dict[str, Any],
    *,
    json_path: Path | str | None = None,
    md_path: Path | str | None = None,
) -> None:
    if json_path is not None:
        _write_json(json_path, payload)
    if md_path is not None:
        target = Path(md_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(format_adapter_markdown(payload), encoding="utf-8")


def format_adapter_markdown(payload: dict[str, Any]) -> str:
    summary = payload.get("summary", {})
    versions = payload.get("adapter_versions", {})
    lines = [
        "# Filter Witness adapter discrepancy report",
        "",
        f"Generated: {payload.get('generated_at', '')}",
        "",
        "Adapter versions:",
        "",
        f"- `llama-index-vector-stores-chroma=={versions.get('llama-index-vector-stores-chroma', '?')}`",
        f"- `llama-index-vector-stores-qdrant=={versions.get('llama-index-vector-stores-qdrant', '?')}`",
        f"- `llama-index-core=={versions.get('llama-index-core', '?')}`",
        f"- `chromadb=={versions.get('chromadb', '?')}`",
        f"- `qdrant-client=={versions.get('qdrant-client', '?')}`",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| MetadataFilters cases | {summary.get('total_cases', 0)} |",
        f"| Both translators returned filters | {summary.get('both_translated', 0)} |",
        f"| Silent semantic discrepancies | {summary.get('silent_discrepancies', 0)} |",
        f"| Compatible (no witness) | {summary.get('compatible', 0)} |",
        f"| Capability gaps (one/both translators unsupported) | {summary.get('capability_gaps', 0)} |",
        f"| Engine / verification errors | {summary.get('engine_errors', 0)} |",
        f"| Witnesses verified in both engines | {summary.get('witnesses_verified', 0)} |",
        "",
        "## Outcomes",
        "",
        "| Case | Outcome | Minimal witness (Chroma / Qdrant) | Source error | Destination error |",
        "|---|---|---|---|---|",
    ]
    for outcome in payload.get("summary", {}).get("outcomes", []):
        witness = outcome.get("primary_witness")
        witness_text = ""
        if witness:
            witness_text = json.dumps(witness.get("metadata"), ensure_ascii=False, sort_keys=True)
            witness_text += (
                f" ({witness.get('isolated_source_eligible')}/"
                f"{witness.get('isolated_destination_eligible')})"
            )
        lines.append(
            f"| {outcome['id']} | {outcome['outcome']} | {_cell(witness_text, 140)} | "
            f"{_cell(outcome.get('source_error'), 120)} | "
            f"{_cell(outcome.get('destination_error'), 120)} |"
        )
    lines.append("")
    return "\n".join(lines)
