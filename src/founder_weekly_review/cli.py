from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from .analysis import analyze
from .metrics import load_metrics, load_metrics_from_url, validate_weeks
from .reporting import write_outputs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate a founder weekly operating review.")
    parser.add_argument("--metrics", type=Path, help="Weekly metrics CSV.")
    parser.add_argument("--google-sheet-csv-url", help="Published Google Sheets CSV export URL.")
    parser.add_argument("--config", type=Path, help="JSON risk thresholds")
    parser.add_argument("--expected-start", help="Expected first ISO week")
    parser.add_argument("--expected-end", help="Expected last ISO week")
    parser.add_argument("--context", type=Path, help="Company context Markdown file.")
    parser.add_argument("--out", type=Path, default=Path("outputs/demo"), help="Output directory.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if bool(args.metrics) == bool(args.google_sheet_csv_url):
        raise SystemExit("Pass exactly one of --metrics or --google-sheet-csv-url.")
    try:
        context = args.context.read_text(encoding="utf-8") if args.context else ""
        config = json.loads(args.config.read_text()) if args.config else None
        metrics = load_metrics_from_url(args.google_sheet_csv_url, args.expected_start, args.expected_end) if args.google_sheet_csv_url else load_metrics(args.metrics)
        validate_weeks(metrics, args.expected_start, args.expected_end)
        result = analyze(metrics, context=context, thresholds=config)
        write_outputs(result, args.out)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Error: {exc}")
        return 1
    print(f"Generated weekly operating review in {args.out}")
    return 0
