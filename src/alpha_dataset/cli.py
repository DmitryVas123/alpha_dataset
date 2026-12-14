"""Command-line entry point for ``alpha-dataset``."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from alpha_dataset import __version__
from alpha_dataset.alpha_api import alpha
from alpha_dataset.cache import save_screening_cache
from alpha_dataset.ingest import fetch_dataset
from alpha_dataset.manifest import CANDIDATE_DATASETS, require_approved
from alpha_dataset.quality_report import (
    format_quality_markdown,
    format_quality_text,
    summarize_quality,
)
from alpha_dataset.screening import iter_track_files, screen_bytes


def _cmd_status() -> int:
    print(f"alpha-dataset {__version__}")
    print(f"alpha-gpx     {alpha.__version__} (algorithm {alpha.ALGORITHM_VERSION})")
    print(f"methods       {', '.join(alpha.SCENARIO_METHODS)}")
    print()
    print("Registered datasets:")
    for entry in CANDIDATE_DATASETS.values():
        ready = "ready" if entry.is_ready else "blocked"
        print(
            f"  - {entry.dataset_id}: status={entry.status.value}, "
            f"timestamps_verified={entry.timestamps_verified}, [{ready}]"
        )
    return 0


def _cmd_fetch(dataset_id: str, data_dir: Path, *, force: bool) -> int:
    try:
        result = fetch_dataset(dataset_id, data_dir, force=force)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"Dataset:          {result.dataset_id}")
    print(f"Target dir:       {result.target_dir}")
    print(f"Access date UTC:  {result.access_date_utc}")
    print(f"Hikes listed:     {result.total_listed}")
    print(f"Downloaded:       {result.downloaded}")
    print(f"Skipped existing: {result.skipped_existing}")
    print(f"Not found (404):  {result.not_found}")
    print(f"Failed:           {result.failed}")
    return 0 if result.failed == 0 else 1


def _cmd_screen(
    dataset_id: str,
    data_dir: Path,
    cache_dir: Path,
    *,
    write_cache: bool,
    report_out: Path | None,
) -> int:
    try:
        entry = require_approved(dataset_id)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    target = data_dir / entry.dataset_id
    if not target.is_dir():
        print(f"error: dataset directory not found: {target}", file=sys.stderr)
        return 2

    report = screen_bytes(iter_track_files(target))
    summary = summarize_quality(report, entry)
    print(format_quality_text(summary))

    if write_cache:
        cache_file = save_screening_cache(
            report,
            entry.dataset_id,
            cache_dir,
            screened_at_utc=summary.generated_at_utc,
        )
        print(f"Cache written:              {cache_file}")

    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(format_quality_markdown(summary), encoding="utf-8")
        print(f"Report written:             {report_out}")

    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="alpha-dataset",
        description="Public hike benchmarks for ALPHA (via alpha.library).",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Show ALPHA version and dataset approval status.")

    fetch_parser = sub.add_parser(
        "fetch",
        help="Download an approved dataset into data/raw/<dataset_id>/.",
    )
    fetch_parser.add_argument("dataset_id", help="Registered dataset identifier.")
    fetch_parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/raw"),
        help="Root directory for local raw datasets (default: data/raw).",
    )
    fetch_parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download files even if they already exist locally.",
    )

    screen_parser = sub.add_parser(
        "screen",
        help="Screen an approved dataset in data/raw/<dataset_id>/.",
    )
    screen_parser.add_argument("dataset_id", help="Registered dataset identifier.")
    screen_parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/raw"),
        help="Root directory holding local raw datasets (default: data/raw).",
    )
    screen_parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/cache"),
        help="Directory for local summary caches (default: data/cache).",
    )
    screen_parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Do not write a local summary cache JSON file.",
    )
    screen_parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional path to write an aggregate-only Markdown quality report.",
    )

    args = parser.parse_args(argv)
    if args.command == "status":
        return _cmd_status()
    if args.command == "fetch":
        return _cmd_fetch(args.dataset_id, args.data_dir, force=args.force)
    if args.command == "screen":
        return _cmd_screen(
            args.dataset_id,
            args.data_dir,
            args.cache_dir,
            write_cache=not args.no_cache,
            report_out=args.report_out,
        )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
