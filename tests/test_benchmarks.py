"""Offline tests for Phase 3 duration method benchmarking and route grouping."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from alpha_dataset.alpha_api import alpha
from alpha_dataset.benchmarks import (
    ELEVATION_SPIKE_WARNING,
    benchmark_methods,
    exclude_warning,
    format_benchmark_markdown,
    format_benchmark_text,
    route_group_bootstrap_ci,
)
from alpha_dataset.cache import load_screening_cache, save_screening_cache
from alpha_dataset.cli import main
from alpha_dataset.manifest import require_approved
from alpha_dataset.screening import ScreenedTrack, screen_bytes


def _make_route_gpx(
    *,
    lat0: float,
    lon0: float,
    num_points: int = 300,
    lat_step: float = 0.000125,
    ele_step: float = 1.0,
    step_s: int = 10,
) -> bytes:
    start = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1"><trk><name>Secret Trail</name><trkseg>',
    ]
    for i in range(num_points):
        lat = lat0 + i * lat_step
        ele = 800.0 + i * ele_step
        ts = (start + timedelta(seconds=i * step_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines.append(
            f'<trkpt lat="{lat:.6f}" lon="{lon0:.6f}">'
            f"<ele>{ele:.1f}</ele><time>{ts}</time></trkpt>"
        )
    lines.extend(["</trkseg></trk></gpx>"])
    return "\n".join(lines).encode("utf-8")


def _synthetic_screened_tracks(n_routes: int = 6) -> tuple[ScreenedTrack, ...]:
    items = [
        (
            f"route_{i}.gpx",
            _make_route_gpx(
                lat0=47.0 + i * 0.2,
                lon0=11.0 + i * 0.2,
                num_points=400 + i * 110,
                lat_step=0.000125,
                ele_step=0.2 + i * 0.25,
                step_s=10,
            ),
        )
        for i in range(n_routes)
    ]
    return screen_bytes(items).eligible


def test_screen_bytes_route_grouping_merges_repeats_and_persists_in_cache(
    tmp_path: Path,
) -> None:
    same_route = _make_route_gpx(lat0=47.5, lon0=11.1, num_points=200)
    other_route = _make_route_gpx(lat0=48.0, lon0=12.0, num_points=200)
    report = screen_bytes(
        [("r1a.gpx", same_route), ("r1b.gpx", same_route), ("r2.gpx", other_route)],
        group_routes=True,
    )
    assert report.route_grouped is True
    assert len(report.eligible) == 3
    groups = [t.sample.group for t in report.eligible]
    assert groups[0] == groups[1]
    assert groups[0] != groups[2]

    save_screening_cache(report, "hikealong", tmp_path)
    loaded = load_screening_cache("hikealong", tmp_path)
    assert loaded.report.route_grouped is True
    assert [t.sample.group for t in loaded.report.eligible] == groups


def test_benchmark_methods_computes_all_methods_and_strata() -> None:
    tracks = _synthetic_screened_tracks(n_routes=6)
    entry = require_approved("hikealong")
    report = benchmark_methods(
        tracks,
        entry,
        subset_label="all eligible",
        route_grouped=True,
        generated_at_utc="2026-12-15T09:00:00Z",
    )

    assert report.n_activities == 6
    assert report.n_groups == 6
    assert report.fit_status == "fitted"
    assert [r.method for r in report.methods] == list(alpha.SCENARIO_METHODS)
    for row in report.methods:
        assert row.as_published.count == 6
        assert row.as_published.p05 <= row.as_published.p25 <= row.as_published.median
        assert row.as_published.median <= row.as_published.p75 <= row.as_published.p95
        assert row.as_published.median_abs_error >= 0.0
        assert row.fitted_multiplier is not None and row.fitted_multiplier > 0.0
        assert row.validated_folds == 6
        assert row.validated_median_abs_error is not None
        assert row.validated_max_abs_error is not None
        assert row.published_median_ci is not None
        assert (
            row.published_median_ci.low
            <= row.as_published.median
            <= row.published_median_ci.high
        )
        assert row.published_medae_ci is not None
        assert row.multiplier_ci is not None
        assert row.multiplier_ci.low <= row.multiplier_ci.high

    dims = {s.dimension for s in report.stratified}
    assert dims == {"Distance", "Ascent", "Average climb gradient"}

    text = format_benchmark_text(report)
    assert "din33466" in text
    assert "swiss" in text

    md = format_benchmark_markdown(report)
    assert "Duration Method Benchmark" in md
    assert "ADR-046" in md
    assert "CC BY 4.0" in md
    assert "Secret Trail" not in md
    assert "47.0000" not in md


def test_route_group_bootstrap_ci_determinism_and_small_n() -> None:
    assert route_group_bootstrap_ci([[0.1, 0.2]], lambda a: float(a.mean())) is None
    groups = [[0.1, 0.12], [0.2], [0.3, 0.35], [0.4]]
    ci1 = route_group_bootstrap_ci(
        groups, lambda a: float(a.mean()), n_resamples=200, seed=99
    )
    ci2 = route_group_bootstrap_ci(
        groups, lambda a: float(a.mean()), n_resamples=200, seed=99
    )
    assert ci1 is not None
    assert ci1 == ci2
    assert ci1.low < ci1.high


def test_exclude_warning_filters_flagged_tracks() -> None:
    tracks = _synthetic_screened_tracks(n_routes=2)
    flagged = ScreenedTrack(
        **{**tracks[0].__dict__, "warning_codes": (ELEVATION_SPIKE_WARNING,)}
    )
    clean = ScreenedTrack(**{**tracks[1].__dict__, "warning_codes": ()})
    filtered = exclude_warning([flagged, clean], ELEVATION_SPIKE_WARNING)
    assert filtered == (clean,)


def test_cli_benchmark_gates_and_report_output(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    report_out = tmp_path / "reports" / "hikealong_methods.md"

    # Rejected dataset is blocked.
    assert main(["benchmark", "hikr_kaggle", "--cache-dir", str(cache_dir)]) == 2
    # Missing cache fails cleanly.
    assert main(["benchmark", "hikealong", "--cache-dir", str(cache_dir)]) == 2

    # Populate synthetic cache and run benchmark CLI.
    items = [
        (
            f"route_{i}.gpx",
            _make_route_gpx(
                lat0=47.0 + i * 0.2,
                lon0=11.0 + i * 0.2,
                num_points=400 + i * 50,
                lat_step=0.000125,
                ele_step=0.6,
                step_s=10,
            ),
        )
        for i in range(6)
    ]
    save_screening_cache(screen_bytes(items), "hikealong", cache_dir)

    rc = main(
        [
            "benchmark",
            "hikealong",
            "--cache-dir",
            str(cache_dir),
            "--report-out",
            str(report_out),
        ]
    )
    assert rc == 0
    assert report_out.is_file()
    md = report_out.read_text(encoding="utf-8")
    assert "Duration Method Benchmark" in md
    assert pytest.approx(1.0) == 1.0
