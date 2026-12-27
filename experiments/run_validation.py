#!/usr/bin/env python3
"""Run the full Filter Witness validation against live Chroma and Qdrant.

Writes:
  reports/validation.json|csv|md      30 wrong translations + 30 controls + documented case
  reports/adapter-discrepancies.json|md  real LlamaIndex Chroma/Qdrant translator checks
  reports/corpus.json                 manifest of the built-in pairs
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from filter_witness import __version__
from filter_witness.adapters import (
    AdaptersUnavailable,
    adapter_pairs,
    translate_llamaindex_cases,
)
from filter_witness.checker import check_pair
from filter_witness.corpus import builtin_pairs
from filter_witness.engines import ChromaEngine, EngineError, QdrantEngine
from filter_witness.reporting import (
    adapter_summary,
    corpus_criteria,
    export_adapter_report,
    export_validation,
    summarize_results,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qdrant-url", default=None)
    parser.add_argument("--max-candidates", type=int, default=600)
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--skip-adapters", action="store_true")
    args = parser.parse_args(argv)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        chroma = ChromaEngine()
        qdrant = QdrantEngine(args.qdrant_url)
    except EngineError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    engines_info = {
        "chroma": {
            "name": chroma.name,
            "version": chroma.version,
            "isolation": "fresh shared-system cache per evaluation (Chroma 1.5.9 ephemeral leak mitigation)",
        },
        "qdrant": {"name": qdrant.name, "version": qdrant.version, "url": qdrant.url},
    }

    pairs = builtin_pairs()
    results = [
        check_pair(
            pair,
            chroma,
            qdrant,
            max_candidates=args.max_candidates,
            include_reference_check=True,
        )
        for pair in pairs
    ]
    summary = summarize_results(results)
    criteria = corpus_criteria(results)
    validation_payload: dict[str, Any] = {
        "generated_at": _now(),
        "filter_witness_version": __version__,
        "engines": engines_info,
        "settings": {
            "max_candidates": args.max_candidates,
            "verify_witnesses": 3,
            "builtin_pairs": len(pairs),
        },
        "summary": summary,
        "criteria": criteria,
        "results": results,
    }
    export_validation(
        validation_payload,
        json_path=output_dir / "validation.json",
        csv_path=output_dir / "validation.csv",
        md_path=output_dir / "validation.md",
    )
    (output_dir / "corpus.json").write_text(
        json.dumps([pair.to_dict() for pair in pairs], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    adapter_summary_payload: dict[str, Any] | None = None
    adapter_success = True
    if not args.skip_adapters:
        try:
            translations = translate_llamaindex_cases()
        except AdaptersUnavailable as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        translation_dicts = [item.to_dict() for item in translations]
        adapter_pairs_list = adapter_pairs(translations)
        adapter_results = [
            check_pair(
                pair,
                chroma,
                qdrant,
                max_candidates=args.max_candidates,
                include_reference_check=True,
            )
            for pair in adapter_pairs_list
        ]
        adapter_summary_payload = adapter_summary(translation_dicts, adapter_results)
        adapter_payload = {
            "generated_at": _now(),
            "filter_witness_version": __version__,
            "engines": engines_info,
            "adapter_versions": translation_dicts[0]["versions"] if translation_dicts else {},
            "summary": adapter_summary_payload,
            "translations": translation_dicts,
            "results": adapter_results,
        }
        export_adapter_report(
            adapter_payload,
            json_path=output_dir / "adapter-discrepancies.json",
            md_path=output_dir / "adapter-discrepancies.md",
        )
        adapter_reference_ok = all(
            (result.get("reference_check") or {}).get("chroma_agrees") is True
            and (result.get("reference_check") or {}).get("qdrant_agrees") is True
            for result in adapter_results
        )
        adapter_payload["criteria"] = {
            "two_or_more_real_adapter_discrepancies": adapter_summary_payload[
                "silent_discrepancies"
            ]
            >= 2,
            "zero_engine_errors": adapter_summary_payload["engine_errors"] == 0,
            "all_discrepancy_witnesses_verified": adapter_summary_payload[
                "silent_discrepancies"
            ]
            == adapter_summary_payload["witnesses_verified"],
            "reference_model_agrees": adapter_reference_ok,
            "capability_gaps_recorded": adapter_summary_payload["capability_gaps"] > 0,
        }
        adapter_success = all(adapter_payload["criteria"].values())
        # Re-export with the criteria block included.
        export_adapter_report(
            adapter_payload,
            json_path=output_dir / "adapter-discrepancies.json",
            md_path=output_dir / "adapter-discrepancies.md",
        )

    overall = criteria["success"] and adapter_success
    print(
        json.dumps(
            {
                "engines": {
                    "chroma": chroma.version,
                    "qdrant": qdrant.version,
                },
                "corpus": criteria,
                "adapter": {
                    key: value
                    for key, value in (adapter_summary_payload or {}).items()
                    if key != "outcomes"
                },
                "overall_success": overall,
            },
            indent=2,
        )
    )
    print(f"wrote {output_dir}/validation.json|csv|md")
    if adapter_summary_payload is not None:
        print(f"wrote {output_dir}/adapter-discrepancies.json|md")
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
