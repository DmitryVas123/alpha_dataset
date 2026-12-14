"""Command-line entry point for ``alpha-dataset``."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from alpha_dataset import __version__
from alpha_dataset.alpha_api import alpha
from alpha_dataset.manifest import CANDIDATE_DATASETS, require_approved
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


def _cmd_screen(dataset_id: str, data_dir: Path) -> int:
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
    print(f"Dataset:           {entry.dataset_id} ({entry.name})")
    print(
        f"ALPHA:             {report.alpha_version} "
        f"(algorithm {report.algorithm_version})"
    )
    print(f"Files seen:        {report.files_seen}")
    print(f"Tracks seen:       {report.tracks_seen}")
    print(f"Eligible samples:  {len(report.eligible)}")
    if report.read_errors:
        print("Read errors:")
        for code, count in report.read_errors.items():
            print(f"  {code}: {count}")
    if report.rejection_reasons:
        print("Rejection reasons:")
        for reason, count in report.rejection_reasons.items():
            print(f"  {reason}: {count}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="alpha-dataset",
        description="Public hike benchmarks for ALPHA (via alpha.library).",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Show ALPHA version and dataset approval status.")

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

    args = parser.parse_args(argv)
    if args.command == "status":
        return _cmd_status()
    if args.command == "screen":
        return _cmd_screen(args.dataset_id, args.data_dir)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
