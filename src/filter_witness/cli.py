"""Command-line interface for Filter Witness."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .checker import check_pair
from .corpus import builtin_pairs
from .engines import (
    EngineError,
    QdrantEngine,
    ReferenceChromaEngine,
    ReferenceQdrantEngine,
)
from .reporting import (
    ERROR_STATUSES,
    adapter_summary,
    corpus_criteria,
    export_adapter_report,
    export_validation,
    summarize_results,
)

CATEGORIES = ("incorrect", "control", "documented")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_engines(args: argparse.Namespace) -> tuple[Any, Any, dict[str, Any]]:
    if args.engines == "model":
        return (
            ReferenceChromaEngine(),
            ReferenceQdrantEngine(),
            {
                "chroma": {"name": "chroma-reference", "version": "model"},
                "qdrant": {"name": "qdrant-reference", "version": "model"},
            },
        )
    from .engines import ChromaEngine

    chroma = ChromaEngine()
    qdrant = QdrantEngine(getattr(args, "qdrant_url", None))
    return (
        chroma,
        qdrant,
        {
            "chroma": {"name": chroma.name, "version": chroma.version},
            "qdrant": {
                "name": qdrant.name,
                "version": qdrant.version,
                "url": qdrant.url,
            },
        },
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="filter-witness",
        description="Find metadata records where paired Chroma/Qdrant filters disagree.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    list_parser = sub.add_parser("list", help="List the built-in filter pairs.")
    list_parser.add_argument("--category", choices=CATEGORIES)
    list_parser.add_argument("--json", action="store_true", dest="as_json")
    list_parser.add_argument("--manifest", help="Write full pair manifest JSON.")

    check_parser = sub.add_parser(
        "check", help="Run witnesses for built-in wrong translations and controls."
    )
    check_parser.add_argument("--pair", action="append", dest="pairs")
    check_parser.add_argument("--category", action="append", choices=CATEGORIES, dest="categories")
    check_parser.add_argument("--engines", choices=("live", "model"), default="live")
    check_parser.add_argument("--qdrant-url")
    check_parser.add_argument("--max-candidates", type=int, default=600)
    check_parser.add_argument("--json-out")
    check_parser.add_argument("--csv-out")
    check_parser.add_argument("--md-out")
    check_parser.add_argument("--quiet", action="store_true")

    adapters_parser = sub.add_parser(
        "adapters",
        help="Translate LlamaIndex MetadataFilters with real Chroma/Qdrant adapters and check them.",
    )
    adapters_parser.add_argument("--engines", choices=("live", "model"), default="live")
    adapters_parser.add_argument("--qdrant-url")
    adapters_parser.add_argument("--max-candidates", type=int, default=600)
    adapters_parser.add_argument("--json-out")
    adapters_parser.add_argument("--md-out")
    adapters_parser.add_argument("--quiet", action="store_true")
    return parser


def _cmd_list(args: argparse.Namespace) -> int:
    pairs = [pair for pair in builtin_pairs() if not args.category or pair.category == args.category]
    payload = [pair.to_dict() for pair in pairs]
    if args.manifest:
        target = Path(args.manifest)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        for pair in pairs:
            tags = ",".join(pair.tags)
            print(
                f"{pair.id:42} {pair.category:10} {str(pair.expected or ''):10} "
                f"{pair.title} [{tags}]"
            )
        print(f"\n{len(pairs)} pair(s)")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    all_pairs = builtin_pairs()
    pairs = all_pairs
    if args.categories:
        wanted_categories = set(args.categories)
        pairs = [pair for pair in pairs if pair.category in wanted_categories]
    if args.pairs:
        by_id = {pair.id: pair for pair in all_pairs}
        unknown = [pair_id for pair_id in args.pairs if pair_id not in by_id]
        if unknown:
            print(f"error: unknown pair id(s): {', '.join(unknown)}", file=sys.stderr)
            return 2
        wanted = set(args.pairs)
        pairs = [pair for pair in pairs if pair.id in wanted]
    if not pairs:
        print("error: no pairs selected", file=sys.stderr)
        return 2
    try:
        source_engine, destination_engine, engines_info = _parse_engines(args)
    except EngineError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    include_reference = args.engines == "live"
    results = [
        check_pair(
            pair,
            source_engine,
            destination_engine,
            max_candidates=args.max_candidates,
            include_reference_check=include_reference,
        )
        for pair in pairs
    ]
    summary = summarize_results(results)
    criteria = corpus_criteria(results)
    payload = {
        "generated_at": _now(),
        "filter_witness_version": __version__,
        "engines": engines_info,
        "settings": {
            "max_candidates": args.max_candidates,
            "selected_categories": sorted({pair.category for pair in pairs}),
        },
        "summary": summary,
        "criteria": criteria,
        "results": results,
    }
    export_validation(
        payload,
        json_path=args.json_out,
        csv_path=args.csv_out,
        md_path=args.md_out,
    )
    failures = [
        result
        for result in results
        if (
            (result["expected"] == "different" and result["status"] != "detected")
            or (result["expected"] == "equivalent" and result["status"] != "clean")
            or result["status"] in ERROR_STATUSES
        )
    ]
    if not args.quiet:
        print(
            f"engines: chroma {engines_info['chroma']['version']} / "
            f"qdrant {engines_info['qdrant']['version']}; pairs: {len(results)}"
        )
        for category in sorted({result["category"] for result in results}):
            subset = [result for result in results if result["category"] == category]
            stats = summary["by_category"][category]
            print(
                f"  {category}: total={stats['total']} detected={stats['detected']} "
                f"clean={stats['clean']} missed={stats['missed']} "
                f"false_alarms={stats['false_alarms']} errors={stats['errors']}"
            )
            del subset
        print(f"  candidates_tested={summary['candidates_tested']}")
        if failures:
            print("  failures:")
            for result in failures:
                print(
                    f"    {result['id']}: status={result['status']} "
                    f"error={result.get('error')} witness={result.get('primary_witness')}"
                )
        else:
            print("  all selected criteria met")
    for label, path in (("JSON", args.json_out), ("CSV", args.csv_out), ("Markdown", args.md_out)):
        if path and not args.quiet:
            print(f"  wrote {label}: {path}")
    return 1 if failures else 0


def _cmd_adapters(args: argparse.Namespace) -> int:
    from .adapters import (
        AdaptersUnavailable,
        adapter_pairs,
        translate_llamaindex_cases,
    )

    try:
        translations = translate_llamaindex_cases()
    except AdaptersUnavailable as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    try:
        source_engine, destination_engine, engines_info = _parse_engines(args)
    except EngineError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    translation_dicts = [item.to_dict() for item in translations]
    pairs = adapter_pairs(translations)
    results = [
        check_pair(
            pair,
            source_engine,
            destination_engine,
            max_candidates=args.max_candidates,
            include_reference_check=args.engines == "live",
        )
        for pair in pairs
    ]
    summary = adapter_summary(translation_dicts, results)
    adapter_versions = translation_dicts[0]["versions"] if translation_dicts else {}
    payload = {
        "generated_at": _now(),
        "filter_witness_version": __version__,
        "engines": engines_info,
        "adapter_versions": adapter_versions,
        "summary": summary,
        "translations": translation_dicts,
        "results": results,
    }
    export_adapter_report(payload, json_path=args.json_out, md_path=args.md_out)
    if not args.quiet:
        print(
            f"adapter cases: {summary['total_cases']}; both translated: {summary['both_translated']}; "
            f"silent discrepancies: {summary['silent_discrepancies']}; "
            f"compatible: {summary['compatible']}; capability gaps: {summary['capability_gaps']}; "
            f"errors: {summary['engine_errors']}"
        )
        for gap in summary["outcomes"]:
            if gap["outcome"] not in ("different", "equivalent"):
                print(f"  {gap['id']}: {gap['outcome']}")
        for label, path in (("JSON", args.json_out), ("Markdown", args.md_out)):
            if path:
                print(f"  wrote {label}: {path}")
    return 0 if summary["engine_errors"] == 0 else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "list":
        return _cmd_list(args)
    if args.command == "check":
        return _cmd_check(args)
    if args.command == "adapters":
        return _cmd_adapters(args)
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
