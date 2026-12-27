from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from filter_witness.cli import main
from filter_witness.reporting import (
    adapter_summary,
    corpus_criteria,
    export_adapter_report,
    export_validation,
    summarize_results,
)


def _builtin_results():
    from filter_witness.checker import check_pair
    from filter_witness.corpus import builtin_pairs
    from filter_witness.engines import ReferenceChromaEngine, ReferenceQdrantEngine

    return [
        check_pair(
            pair,
            ReferenceChromaEngine(),
            ReferenceQdrantEngine(),
            include_reference_check=True,
        )
        for pair in builtin_pairs()
    ]


def test_cli_list_text_json_and_manifest(tmp_path, capsys):
    assert main(["list"]) == 0
    output = capsys.readouterr().out
    assert "61 pair(s)" in output
    assert "inc-01-eq-array" in output
    assert "ctl-30-tautology-or-complement" in output

    assert main(["list", "--category", "incorrect", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 30
    assert {item["category"] for item in payload} == {"incorrect"}

    manifest = tmp_path / "pairs.json"
    assert main(["list", "--manifest", str(manifest)]) == 0
    capsys.readouterr()
    saved = json.loads(manifest.read_text())
    assert len(saved) == 61
    assert {"id", "category", "source_filter", "destination_filter"} <= set(saved[0])


def test_cli_check_model_category_and_exports(tmp_path, capsys):
    json_out = tmp_path / "validation.json"
    csv_out = tmp_path / "validation.csv"
    md_out = tmp_path / "validation.md"
    code = main(
        [
            "check",
            "--engines",
            "model",
            "--category",
            "control",
            "--json-out",
            str(json_out),
            "--csv-out",
            str(csv_out),
            "--md-out",
            str(md_out),
        ]
    )
    assert code == 0
    output = capsys.readouterr().out
    assert "pairs: 30" in output
    assert "clean=30" in output
    assert "all selected criteria met" in output

    payload = json.loads(json_out.read_text())
    assert payload["summary"]["total"] == 30
    assert payload["summary"]["by_status"] == {"clean": 30}
    assert payload["criteria"]["controls_clean"] == 30
    assert payload["criteria"]["false_alarms"] == 0
    assert "id,category,title" in csv_out.read_text()
    assert "doc-01" not in csv_out.read_text()
    markdown = md_out.read_text()
    assert "# Filter Witness validation matrix" in markdown
    assert "ctl-01-eq-red-identity" in markdown


def test_cli_check_full_model_and_pair_selection(tmp_path, capsys):
    json_out = tmp_path / "full.json"
    md_out = tmp_path / "full.md"
    assert main(
        [
            "check",
            "--engines",
            "model",
            "--pair",
            "inc-01-eq-array",
            "--pair",
            "inc-07-ne-as-match-except",
            "--json-out",
            str(json_out),
            "--md-out",
            str(md_out),
        ]
    ) == 0
    output = capsys.readouterr().out
    assert "pairs: 2" in output
    payload = json.loads(json_out.read_text())
    assert {item["id"] for item in payload["results"]} == {
        "inc-01-eq-array",
        "inc-07-ne-as-match-except",
    }
    assert payload["summary"]["by_status"] == {"detected": 2}

    assert main(["check", "--engines", "model", "--json-out", str(json_out)]) == 0
    capsys.readouterr()
    full = json.loads(json_out.read_text())
    assert full["summary"]["total"] == 61
    assert full["criteria"]["success"] is True
    assert full["summary"]["candidates_tested"] > 700


def test_cli_errors_and_version(tmp_path, capsys):
    assert main(["check", "--engines", "model", "--pair", "nope"]) == 2
    assert "unknown pair" in capsys.readouterr().err
    assert main(["check", "--pair", "inc-01-eq-array", "--category", "control"]) == 2
    assert "no pairs selected" in capsys.readouterr().err
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    else:  # pragma: no cover
        raise AssertionError("expected SystemExit")
    assert "filter-witness 0.1.0" in capsys.readouterr().out


def test_reporting_summaries_and_exports(tmp_path):
    results = _builtin_results()
    summary = summarize_results(results)
    assert summary["total"] == 61
    assert summary["by_status"]["detected"] == 31
    assert summary["by_status"]["clean"] == 30
    assert summary["errors"] == 0
    criteria = corpus_criteria(results)
    assert criteria["success"] is True
    assert criteria["unmet_ids"] == []

    payload = {
        "generated_at": "2026-12-27T00:00:00+00:00",
        "engines": {"chroma": {"version": "model"}, "qdrant": {"version": "model"}},
        "summary": summary,
        "criteria": criteria,
        "results": results,
    }
    export_validation(
        payload,
        json_path=tmp_path / "v.json",
        csv_path=tmp_path / "v.csv",
        md_path=tmp_path / "v.md",
    )
    assert json.loads((tmp_path / "v.json").read_text())["summary"]["total"] == 61
    csv_text = (tmp_path / "v.csv").read_text()
    assert "inc-01-eq-array" in csv_text
    assert "doc-01-not-contains-match-except" in csv_text
    assert "ctl-30-tautology-or-complement" in csv_text
    md_text = (tmp_path / "v.md").read_text()
    assert "30 / 30" in md_text
    assert "false alarms: 0" in md_text
    assert "Range contradiction matches nothing" not in md_text  # titles are not in matrix table


def test_adapter_summary_with_synthetic_results(tmp_path):
    translations = [
        {
            "id": "a1",
            "title": "eq",
            "source_filter": {"color": {"$eq": "red"}},
            "destination_filter": {"must": [{"key": "color", "match": {"value": "red"}}]},
            "source_error": None,
            "destination_error": None,
            "versions": {"x": "1"},
        },
        {
            "id": "a2",
            "title": "gap",
            "source_filter": None,
            "destination_filter": {"must": [{"is_empty": {"key": "color"}}]},
            "source_error": "ValueError: unsupported",
            "destination_error": None,
            "versions": {"x": "1"},
        },
        {
            "id": "a3",
            "title": "same",
            "source_filter": {"color": {"$eq": "red"}},
            "destination_filter": {"must": [{"key": "color", "match": {"value": "red"}}]},
            "source_error": None,
            "destination_error": None,
            "versions": {"x": "1"},
        },
    ]
    results = [
        {
            "id": "a1",
            "verdict": "different",
            "status": "different",
            "difference_count": 1,
            "candidates_tested": 3,
            "primary_witness": {"metadata": {"color": ["red"]}, "verified": True},
        },
        {
            "id": "a3",
            "verdict": "equivalent",
            "status": "equivalent",
            "difference_count": 0,
            "candidates_tested": 3,
            "primary_witness": None,
        },
    ]
    summary = adapter_summary(translations, results)
    assert summary["total_cases"] == 3
    assert summary["both_translated"] == 2
    assert summary["silent_discrepancies"] == 1
    assert summary["compatible"] == 1
    assert summary["capability_gaps"] == 1
    assert summary["chroma_unsupported"] == 1
    assert summary["success"] is False  # fewer than two discrepancies
    assert summary["discrepancy_ids"] == ["a1"]
    payload = {
        "generated_at": "2026-12-27T00:00:00+00:00",
        "adapter_versions": {"llama-index-vector-stores-chroma": "0.7.0"},
        "summary": summary,
    }
    export_adapter_report(payload, json_path=tmp_path / "a.json", md_path=tmp_path / "a.md")
    saved = json.loads((tmp_path / "a.json").read_text())
    assert saved["summary"]["silent_discrepancies"] == 1
    md = (tmp_path / "a.md").read_text()
    assert "# Filter Witness adapter discrepancy report" in md
    assert "a1" in md
    assert "chroma_unsupported" in md


def test_cli_adapters_model_when_available(tmp_path, capsys):
    if importlib.util.find_spec("llama_index") is None:
        return
    json_out = tmp_path / "adapters.json"
    md_out = tmp_path / "adapters.md"
    code = main(
        [
            "adapters",
            "--engines",
            "model",
            "--json-out",
            str(json_out),
            "--md-out",
            str(md_out),
        ]
    )
    assert code == 0
    output = capsys.readouterr().out
    assert "adapter cases: 19" in output
    assert "silent discrepancies: 15" in output
    assert "capability gaps: 4" in output
    payload = json.loads(json_out.read_text())
    assert payload["summary"]["both_translated"] == 15
    assert payload["summary"]["capability_gaps"] == 4
    assert len(payload["translations"]) == 19
    assert len(payload["results"]) == 15
    assert md_out.exists()
    assert Path(json_out).exists()
