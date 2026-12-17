"""Command-line entry point for ``alpha-dataset``."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from alpha_dataset import __version__
from alpha_dataset.alpha_api import alpha
from alpha_dataset.alpine_stress import (
    format_alpine_stress_markdown,
    format_alpine_stress_text,
    run_alpine_stress_test,
)
from alpha_dataset.benchmarks import (
    ELEVATION_SPIKE_WARNING,
    benchmark_methods,
    exclude_warning,
    format_benchmark_markdown,
    format_benchmark_text,
)
from alpha_dataset.cache import load_screening_cache, save_screening_cache
from alpha_dataset.dem import DemTileSampler
from alpha_dataset.experimental_methods import (
    collect_experimental_samples,
    compare_experimental_methods,
    filter_spike_free,
    format_experimental_markdown,
    format_experimental_text,
)
from alpha_dataset.fit_check import (
    cross_check_fit_files,
    format_fit_check_markdown,
    format_fit_check_text,
    iter_fit_files,
)
from alpha_dataset.ingest import (
    HIKEALONG_INDEX_NAME,
    fetch_dataset,
    parse_hikealong_trails,
)
from alpha_dataset.learning_curves import (
    MovingSpeedSensitivityRow,
    OverlapSensitivityRow,
    evaluate_learning_curves,
    format_learning_curves_markdown,
    format_learning_curves_text,
    sweep_moving_speed_threshold,
    sweep_overlap_threshold,
)
from alpha_dataset.manifest import CANDIDATE_DATASETS, require_approved
from alpha_dataset.quality_report import (
    format_quality_markdown,
    format_quality_text,
    summarize_quality,
)
from alpha_dataset.recovery import evaluate_recovery, format_recovery_markdown
from alpha_dataset.repeats import check_route_groups, format_repeats_markdown
from alpha_dataset.screening import iter_track_files, screen_bytes
from alpha_dataset.summary_report import (
    build_benchmark_summary,
    format_summary_markdown,
    write_summary_json,
)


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


def _cmd_fetch(
    dataset_id: str,
    data_dir: Path,
    *,
    force: bool,
) -> int:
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
    group_routes: bool,
    elevation: str,
    dem_cache_dir: Path,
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

    if elevation == "dem":
        with DemTileSampler(dem_cache_dir) as sampler:
            report = screen_bytes(
                iter_track_files(target),
                group_routes=group_routes,
                elevation_replacer=sampler.replace_track_elevation,
            )
    else:
        report = screen_bytes(iter_track_files(target), group_routes=group_routes)
    summary = summarize_quality(report, entry)
    print(format_quality_text(summary))
    if group_routes:
        distinct_groups = len({t.sample.group for t in report.eligible})
        print(f"Distinct route groups:      {distinct_groups}")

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


def _cmd_benchmark(
    dataset_id: str,
    cache_dir: Path,
    *,
    report_out: Path | None,
) -> int:
    try:
        entry = require_approved(dataset_id)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        cached = load_screening_cache(entry.dataset_id, cache_dir)
    except FileNotFoundError:
        print(
            f"error: screening cache not found for {entry.dataset_id!r} in "
            f"{cache_dir}. Run `alpha-dataset screen {entry.dataset_id}` first.",
            file=sys.stderr,
        )
        return 2

    all_tracks = cached.report.eligible
    report = benchmark_methods(
        all_tracks,
        entry,
        subset_label="all eligible",
        route_grouped=cached.report.route_grouped,
    )
    print(format_benchmark_text(report))

    clean_tracks = exclude_warning(all_tracks, ELEVATION_SPIKE_WARNING)
    clean_report = (
        benchmark_methods(
            clean_tracks,
            entry,
            subset_label=f"clean (excluding {ELEVATION_SPIKE_WARNING})",
            route_grouped=cached.report.route_grouped,
            generated_at_utc=report.generated_at_utc,
        )
        if len(clean_tracks) != len(all_tracks)
        else None
    )
    if clean_report is not None:
        print()
        print(format_benchmark_text(clean_report))

    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(
            format_benchmark_markdown(report, clean_report=clean_report),
            encoding="utf-8",
        )
        print(f"\nReport written: {report_out}")

    return 0


def _cmd_learning_curves(
    dataset_id: str,
    cache_dir: Path,
    data_dir: Path,
    *,
    n_trials: int,
    seed: int,
    check_thresholds: bool,
    report_out: Path | None,
) -> int:
    try:
        entry = require_approved(dataset_id)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        cached = load_screening_cache(entry.dataset_id, cache_dir)
    except FileNotFoundError:
        print(
            f"error: screening cache not found for {entry.dataset_id!r} in "
            f"{cache_dir}. Run `alpha-dataset screen {entry.dataset_id} "
            "--group-routes` first.",
            file=sys.stderr,
        )
        return 2

    all_tracks = cached.report.eligible
    clean_tracks = exclude_warning(all_tracks, ELEVATION_SPIKE_WARNING)
    target_tracks = clean_tracks if clean_tracks else all_tracks
    subset_label = (
        f"clean (excluding {ELEVATION_SPIKE_WARNING})"
        if len(clean_tracks) != len(all_tracks) and clean_tracks
        else "all eligible"
    )

    moving_rows: tuple[MovingSpeedSensitivityRow, ...] = ()
    overlap_rows: tuple[OverlapSensitivityRow, ...] = ()
    if check_thresholds:
        raw_target = data_dir / entry.dataset_id
        if not raw_target.is_dir():
            print(
                f"error: dataset directory not found for threshold checks: "
                f"{raw_target}",
                file=sys.stderr,
            )
            return 2
        raw_items = list(iter_track_files(raw_target))
        group_map = {t.track_index: t.sample.group for t in all_tracks}
        moving_rows = sweep_moving_speed_threshold(raw_items, group_by_index=group_map)
        overlap_rows = sweep_overlap_threshold(raw_items, clean_tracks=target_tracks)

    report = evaluate_learning_curves(
        target_tracks,
        entry,
        subset_label=subset_label,
        n_trials=n_trials,
        seed=seed,
        moving_speed_sensitivity=moving_rows,
        overlap_sensitivity=overlap_rows,
    )
    print(format_learning_curves_text(report))

    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(format_learning_curves_markdown(report), encoding="utf-8")
        print(f"\nReport written: {report_out}")

    return 0


def _cmd_repeats(dataset_id: str, data_dir: Path, *, report_out: Path | None) -> int:
    try:
        entry = require_approved(dataset_id)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    target = data_dir / entry.dataset_id
    index = target / HIKEALONG_INDEX_NAME
    if entry.dataset_id != "hikealong" or not index.is_file():
        print(
            f"error: no trail index for {entry.dataset_id!r} (expected {index}; "
            "run `alpha-dataset fetch hikealong`)",
            file=sys.stderr,
        )
        return 2
    trails = parse_hikealong_trails(index.read_text(encoding="utf-8"))
    report = check_route_groups(
        iter_track_files(target), {f"{slug}.gpx": t for slug, t in trails.items()}
    )
    text = format_repeats_markdown(report, entry.attribution_text)
    print(text)
    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(text, encoding="utf-8")
        print(f"Report written: {report_out}")
    return 0


def _cmd_recovery(
    *, seeds: int, n_routes: int, repeats: int, report_out: Path | None
) -> int:
    if seeds < 1 or n_routes < 1 or repeats < 1:
        print("error: --seeds, --routes, and --repeats must be >= 1", file=sys.stderr)
        return 2
    report = evaluate_recovery(
        seeds=tuple(range(seeds)), n_routes=n_routes, repeats=repeats
    )
    text = format_recovery_markdown(report)
    print(text)
    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(text, encoding="utf-8")
        print(f"Report written: {report_out}")
    return 0


def _cmd_fit_check(directory: Path, *, report_out: Path | None) -> int:
    if not directory.is_dir():
        print(f"error: FIT directory not found: {directory}", file=sys.stderr)
        return 2

    summary = cross_check_fit_files(iter_fit_files(directory))
    print(format_fit_check_text(summary))

    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(format_fit_check_markdown(summary), encoding="utf-8")
        print(f"\nReport written: {report_out}")

    return 0 if summary.mismatch_count == 0 and summary.alpha_error_count == 0 else 1


def _cmd_summary(
    dataset_id: str,
    cache_dir: Path,
    *,
    n_trials: int,
    seed: int,
    md_out: Path,
    json_out: Path,
) -> int:
    try:
        entry = require_approved(dataset_id)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        cached = load_screening_cache(entry.dataset_id, cache_dir)
    except FileNotFoundError:
        print(
            f"error: screening cache not found for {entry.dataset_id!r} in "
            f"{cache_dir}. Run `alpha-dataset screen {entry.dataset_id} "
            "--group-routes` first.",
            file=sys.stderr,
        )
        return 2

    summary = build_benchmark_summary(cached, entry, n_trials=n_trials, seed=seed)
    md_out.parent.mkdir(parents=True, exist_ok=True)
    md_out.write_text(format_summary_markdown(summary), encoding="utf-8")
    write_summary_json(summary, json_out)
    print(f"Markdown summary written: {md_out}")
    print(f"JSON summary written:     {json_out}")
    return 0


def _cmd_experiment_methods(
    dataset_id: str,
    data_dir: Path,
    cache_dir: Path,
    *,
    elevation: str,
    dem_cache_dir: Path,
    group_routes: bool,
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

    # Reuse route groups from an existing route-grouped cache when available.
    group_by_index: dict[int, int] | None = None
    route_grouped = group_routes
    try:
        cached = load_screening_cache(entry.dataset_id, cache_dir)
        if cached.report.route_grouped:
            group_by_index = {
                t.track_index: t.sample.group for t in cached.report.eligible
            }
            route_grouped = True
    except FileNotFoundError:
        pass

    raw_items = list(iter_track_files(target))
    modes = ("recorded", "dem") if elevation == "both" else (elevation,)
    reports = []
    for mode in modes:
        if mode == "dem":
            with DemTileSampler(dem_cache_dir) as sampler:
                samples = collect_experimental_samples(
                    raw_items,
                    group_routes=group_routes,
                    group_by_index=group_by_index,
                    elevation_replacer=sampler.replace_track_elevation,
                )
        else:
            samples = collect_experimental_samples(
                raw_items,
                group_routes=group_routes,
                group_by_index=group_by_index,
            )

        rep_all = compare_experimental_methods(
            samples,
            entry,
            elevation_source=mode,
            subset_label="all eligible",
            route_grouped=route_grouped,
        )
        reports.append(rep_all)
        print(format_experimental_text(rep_all))
        print()

        clean = filter_spike_free(samples)
        if clean and len(clean) != len(samples):
            rep_clean = compare_experimental_methods(
                clean,
                entry,
                elevation_source=mode,
                subset_label="clean (excluding ELEVATION_SPIKE_DETECTED)",
                route_grouped=route_grouped,
                generated_at_utc=rep_all.generated_at_utc,
            )
            reports.append(rep_clean)
            print(format_experimental_text(rep_clean))
            print()

    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(format_experimental_markdown(reports), encoding="utf-8")
        print(f"Report written: {report_out}")

    return 0


def _cmd_alpine_stress(*, seed: int, noise_sd: float, report_out: Path | None) -> int:
    report = run_alpine_stress_test(seed=seed, noise_sd=noise_sd)
    print(format_alpine_stress_text(report))
    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(format_alpine_stress_markdown(report), encoding="utf-8")
        print(f"\nReport written: {report_out}")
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
        "--group-routes",
        action="store_true",
        help="Assign repeat-route group IDs via alpha.library.route_groups.",
    )
    screen_parser.add_argument(
        "--elevation",
        choices=("recorded", "dem"),
        default="recorded",
        help="Elevation series to analyse: recorded GPS/baro or Copernicus DEM GLO-30.",
    )
    screen_parser.add_argument(
        "--dem-cache-dir",
        type=Path,
        default=Path("data/cache/dem/cop30"),
        help="Local cache directory for Copernicus DEM GLO-30 tiles.",
    )
    screen_parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional path to write an aggregate-only Markdown quality report.",
    )

    bench_parser = sub.add_parser(
        "benchmark",
        help="Run Phase 3 duration method benchmark on a cached approved dataset.",
    )
    bench_parser.add_argument("dataset_id", help="Registered dataset identifier.")
    bench_parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/cache"),
        help="Directory holding local summary caches (default: data/cache).",
    )
    bench_parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional path to write an aggregate-only Markdown benchmark report.",
    )

    lc_parser = sub.add_parser(
        "learning-curves",
        help="Run Phase 4 personal-fit learning curves and threshold checks.",
    )
    lc_parser.add_argument("dataset_id", help="Registered dataset identifier.")
    lc_parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/cache"),
        help="Directory holding local summary caches (default: data/cache).",
    )
    lc_parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/raw"),
        help="Root directory holding local raw datasets for --check-thresholds.",
    )
    lc_parser.add_argument(
        "--trials",
        type=int,
        default=50,
        help="Number of random route-grouped train/test splits per n (default: 50).",
    )
    lc_parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic RNG seed (default: 42).",
    )
    lc_parser.add_argument(
        "--check-thresholds",
        action="store_true",
        help=(
            "Also sweep moving_min_speed_m_s and RouteGroupParams.min_share "
            "on raw tracks."
        ),
    )
    lc_parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional path to write an aggregate-only Markdown Phase 4 report.",
    )

    fit_parser = sub.add_parser(
        "fit-check",
        help="Cross-check ALPHA's FIT reader against garmin-fit-sdk (ADR-041).",
    )
    fit_parser.add_argument(
        "directory",
        type=Path,
        help="Local directory containing .fit / .fit.gz files to cross-check.",
    )
    fit_parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional path to write an aggregate-only Markdown FIT check report.",
    )

    rep_parser = sub.add_parser(
        "repeats",
        help="Route groups against the log's trail names (HikeAlong only).",
    )
    rep_parser.add_argument("dataset_id", help="Registered dataset identifier.")
    rep_parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/raw"),
        help="Root directory holding local raw datasets (default: data/raw).",
    )
    rep_parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional path to write the aggregate-only Markdown report.",
    )

    rec_parser = sub.add_parser(
        "recovery",
        help="Generated hikes with known speeds: do the fits recover them?",
    )
    rec_parser.add_argument("--seeds", type=int, default=5, help="seeds 0..n-1")
    rec_parser.add_argument("--routes", type=int, default=12, help="routes per run")
    rec_parser.add_argument("--repeats", type=int, default=2, help="walks per route")
    rec_parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional path to write the Markdown report.",
    )

    sum_parser = sub.add_parser(
        "summary",
        help="Generate Phase 6 consolidated Markdown + JSON aggregate summary.",
    )
    sum_parser.add_argument("dataset_id", help="Registered dataset identifier.")
    sum_parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/cache"),
        help="Directory holding local summary caches (default: data/cache).",
    )
    sum_parser.add_argument(
        "--trials",
        type=int,
        default=50,
        help="Monte Carlo trials per n for learning curves (default: 50).",
    )
    sum_parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic RNG seed (default: 42).",
    )
    sum_parser.add_argument(
        "--md-out",
        type=Path,
        default=Path("reports/benchmark_summary.md"),
        help=(
            "Output path for Markdown summary (default: reports/benchmark_summary.md)."
        ),
    )
    sum_parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("reports/benchmark_summary.json"),
        help="Output path for JSON summary (default: reports/benchmark_summary.json).",
    )

    exp_parser = sub.add_parser(
        "experiment-methods",
        help=(
            "Evaluate experimental methods (Munter & Campbell 2019) vs ALPHA built-ins."
        ),
    )
    exp_parser.add_argument("dataset_id", help="Registered dataset identifier.")
    exp_parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/raw"),
        help="Root directory holding local raw datasets (default: data/raw).",
    )
    exp_parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/cache"),
        help="Cache directory to reuse existing route groups (default: data/cache).",
    )
    exp_parser.add_argument(
        "--elevation",
        choices=("recorded", "dem", "both"),
        default="both",
        help="Elevation source to evaluate (default: both).",
    )
    exp_parser.add_argument(
        "--dem-cache-dir",
        type=Path,
        default=Path("data/cache/dem/cop30"),
        help="Local cache directory for Copernicus DEM GLO-30 tiles.",
    )
    exp_parser.add_argument(
        "--group-routes",
        action="store_true",
        help="Compute route groups if no route-grouped cache exists.",
    )
    exp_parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional path to write an aggregate-only Markdown experiment report.",
    )

    alpine_parser = sub.add_parser(
        "alpine-stress",
        help=(
            "Run steep alpine synthetic stress-test for built-in + "
            "experimental methods."
        ),
    )
    alpine_parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic RNG seed (default: 42).",
    )
    alpine_parser.add_argument(
        "--noise-sd",
        type=float,
        default=0.05,
        help="Log-normal hike noise SD for cross-model LOO suite (default: 0.05).",
    )
    alpine_parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional path to write the Markdown stress-test report.",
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
            group_routes=args.group_routes,
            elevation=args.elevation,
            dem_cache_dir=args.dem_cache_dir,
            report_out=args.report_out,
        )
    if args.command == "benchmark":
        return _cmd_benchmark(
            args.dataset_id,
            args.cache_dir,
            report_out=args.report_out,
        )
    if args.command == "learning-curves":
        return _cmd_learning_curves(
            args.dataset_id,
            args.cache_dir,
            args.data_dir,
            n_trials=args.trials,
            seed=args.seed,
            check_thresholds=args.check_thresholds,
            report_out=args.report_out,
        )
    if args.command == "repeats":
        return _cmd_repeats(args.dataset_id, args.data_dir, report_out=args.report_out)
    if args.command == "recovery":
        return _cmd_recovery(
            seeds=args.seeds,
            n_routes=args.routes,
            repeats=args.repeats,
            report_out=args.report_out,
        )
    if args.command == "fit-check":
        return _cmd_fit_check(args.directory, report_out=args.report_out)
    if args.command == "summary":
        return _cmd_summary(
            args.dataset_id,
            args.cache_dir,
            n_trials=args.trials,
            seed=args.seed,
            md_out=args.md_out,
            json_out=args.json_out,
        )
    if args.command == "experiment-methods":
        return _cmd_experiment_methods(
            args.dataset_id,
            args.data_dir,
            args.cache_dir,
            elevation=args.elevation,
            dem_cache_dir=args.dem_cache_dir,
            group_routes=args.group_routes,
            report_out=args.report_out,
        )
    if args.command == "alpine-stress":
        return _cmd_alpine_stress(
            seed=args.seed,
            noise_sd=args.noise_sd,
            report_out=args.report_out,
        )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
