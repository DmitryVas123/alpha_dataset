"""Offline tests for Phase 4 learning curves and provisional threshold checks."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from alpha_dataset.cache import save_screening_cache
from alpha_dataset.cli import main
from alpha_dataset.learning_curves import (
    evaluate_learning_curves,
    format_learning_curves_markdown,
    format_learning_curves_text,
    sweep_moving_speed_threshold,
    sweep_overlap_threshold,
)
from alpha_dataset.manifest import require_approved
from alpha_dataset.screening import screen_bytes


def _make_route_gpx(
    *,
    lat0: float,
    lon0: float,
    num_points: int = 300,
    lat_step: float = 0.000125,
    ele_step: float = 0.6,
    step_s: int = 10,
) -> bytes:
    start = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1"><trk><name>Private Repeat Trail</name><trkseg>',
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


def _synthetic_items_with_repeats() -> list[tuple[str, bytes]]:
    # 7 distinct routes with varied gradients; route 0 repeated 3 times, route 1 twice.
    items: list[tuple[str, bytes]] = []
    for i in range(7):
        gpx = _make_route_gpx(
            lat0=47.0 + i * 0.2,
            lon0=11.0 + i * 0.2,
            num_points=320 + i * 25,
            lat_step=0.000125,
            ele_step=0.15 + i * 0.35,
            step_s=10,
        )
        repeats = 3 if i == 0 else (2 if i == 1 else 1)
        for r in range(repeats):
            items.append((f"r{i}_rep{r}.gpx", gpx))
    return items


def test_evaluate_learning_curves_and_repeat_structure() -> None:
    items = _synthetic_items_with_repeats()
    screened = screen_bytes(items, group_routes=True)
    entry = require_approved("hikealong")

    report = evaluate_learning_curves(
        screened.eligible,
        entry,
        train_group_counts=(3, 5),
        n_trials=8,
        seed=7,
        generated_at_utc="2026-12-15T09:30:00Z",
    )

    assert report.repeats.n_activities == 10
    assert report.repeats.n_groups == 7
    assert report.repeats.multi_repeat_groups == 2
    assert report.repeats.singleton_groups == 5
    assert report.repeats.max_group_size == 3

    assert len(report.grouping_comparison) == 2
    mult_cmp = report.grouping_comparison[0]
    assert mult_cmp.model == "fit_speed_multiplier"
    assert mult_cmp.grouped_folds == 7
    assert mult_cmp.ungrouped_folds == 10

    assert [p.n_train_groups for p in report.multiplier_curve] == [3, 5]
    assert [p.n_train_groups for p in report.split_curve] == [3, 5]
    for pt in report.multiplier_curve:
        assert pt.fitted_trials == 8
        assert pt.oos_medae_median is not None and pt.oos_medae_median >= 0.0

    # Deterministic under fixed seed
    report2 = evaluate_learning_curves(
        screened.eligible,
        entry,
        train_group_counts=(3, 5),
        n_trials=8,
        seed=7,
        generated_at_utc="2026-12-15T09:30:00Z",
    )
    assert report == report2

    text = format_learning_curves_text(report)
    assert "fit_speed_multiplier" in text
    assert "fit_split_speeds" in text

    md = format_learning_curves_markdown(report)
    assert "Personal Fit Learning Curves" in md
    assert "CC BY 4.0" in md
    assert "Private Repeat Trail" not in md
    assert "47.0000" not in md


def test_threshold_sweeps_on_synthetic_tracks() -> None:
    items = _synthetic_items_with_repeats()
    screened = screen_bytes(items, group_routes=True)
    group_map = {t.track_index: t.sample.group for t in screened.eligible}

    moving = sweep_moving_speed_threshold(
        items, group_by_index=group_map, thresholds_m_s=(0.2, 0.3)
    )
    assert [r.moving_min_speed_m_s for r in moving] == [0.2, 0.3]
    assert all(r.eligible_count == 10 for r in moving)
    assert all(r.multiplier is not None for r in moving)

    overlap = sweep_overlap_threshold(
        items, clean_tracks=screened.eligible, thresholds=(0.7, 0.8)
    )
    assert [r.min_share for r in overlap] == [0.7, 0.8]
    assert all(r.n_groups == 7 for r in overlap)


def test_cli_learning_curves_gates_and_report(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    report_out = tmp_path / "reports" / "hikealong_learning_curves.md"

    assert main(["learning-curves", "hikr_kaggle", "--cache-dir", str(cache_dir)]) == 2
    assert main(["learning-curves", "hikealong", "--cache-dir", str(cache_dir)]) == 2

    screened = screen_bytes(_synthetic_items_with_repeats(), group_routes=True)
    save_screening_cache(screened, "hikealong", cache_dir)

    rc = main(
        [
            "learning-curves",
            "hikealong",
            "--cache-dir",
            str(cache_dir),
            "--trials",
            "5",
            "--report-out",
            str(report_out),
        ]
    )
    assert rc == 0
    assert report_out.is_file()
    md = report_out.read_text(encoding="utf-8")
    assert "Personal Fit Learning Curves" in md
