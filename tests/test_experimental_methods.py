"""Offline tests for experimental Munter & Campbell (2019) duration methods."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from alpha_dataset.alpha_api import alpha
from alpha_dataset.cli import main
from alpha_dataset.experimental_methods import (
    EXPERIMENTAL_METHODS,
    ExperimentalTrackSample,
    campbell_moving_s,
    campbell_speed_m_s,
    collect_experimental_samples,
    compare_experimental_methods,
    format_experimental_markdown,
    format_experimental_text,
    munter_moving_s,
)
from alpha_dataset.manifest import require_approved


def _make_gpx(
    *,
    lat0: float = 47.5,
    lon0: float = 11.1,
    num_points: int = 320,
    ele_step: float = 0.6,
    step_s: int = 10,
) -> bytes:
    start = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1"><trk><name>Private Experiment Trail</name><trkseg>',
    ]
    for i in range(num_points):
        lat = lat0 + i * 0.000125
        ele = 800.0 + i * ele_step
        ts = (start + timedelta(seconds=i * step_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines.append(
            f'<trkpt lat="{lat:.6f}" lon="{lon0:.6f}">'
            f"<ele>{ele:.1f}</ele><time>{ts}</time></trkpt>"
        )
    lines.extend(["</trkseg></trk></gpx>"])
    return "\n".join(lines).encode("utf-8")


def test_munter_hand_computed_uphill_and_downhill() -> None:
    # Uphill: 4 km + 400 m ascent -> (4 + 4) / 4 = 2.0 h = 7200 s
    up = alpha.ScenarioInputs(4000.0, 400.0, 0.0, steps=((4000.0, 400.0),))
    assert munter_moving_s(up) == pytest.approx(7200.0)

    # Downhill: 6 km + 600 m descent -> (6 + 6) / 6 = 2.0 h = 7200 s
    down = alpha.ScenarioInputs(6000.0, 0.0, 600.0, steps=((6000.0, -600.0),))
    assert munter_moving_s(down) == pytest.approx(7200.0)


def test_campbell_2019_speeds_and_extreme_slope_clamping() -> None:
    # 10th percentile flat speed is ~1.320 m/s (4.75 km/h)
    v10_flat = campbell_speed_m_s(0.0, "campbell_2019_10")
    assert v10_flat == pytest.approx(1.320, abs=0.01)
    # 50th percentile flat speed is ~2.552 m/s (9.19 km/h)
    v50_flat = campbell_speed_m_s(0.0, "campbell_2019_50")
    assert v50_flat == pytest.approx(2.552, abs=0.01)
    # Extreme slopes clamp cleanly at +/- 30 degrees (no exponential blow-up)
    assert campbell_speed_m_s(85.0, "campbell_2019_10") == pytest.approx(
        campbell_speed_m_s(30.0, "campbell_2019_10")
    )
    assert campbell_speed_m_s(-85.0, "campbell_2019_50") == pytest.approx(
        campbell_speed_m_s(-30.0, "campbell_2019_50")
    )
    # Flat 1 km at 10th percentile
    flat = alpha.ScenarioInputs(1000.0, 0.0, 0.0, steps=((1000.0, 0.0),))
    assert campbell_moving_s(flat, "campbell_2019_10") == pytest.approx(
        1000.0 / v10_flat
    )


def test_experimental_evaluator_matches_alpha_compare_methods_exactly() -> None:
    items = [
        (
            f"r{i}.gpx",
            _make_gpx(
                lat0=47.0 + i * 0.2,
                lon0=11.0 + i * 0.2,
                num_points=320 + i * 30,
                ele_step=0.2 + i * 0.3,
            ),
        )
        for i in range(6)
    ]
    exp_samples = collect_experimental_samples(items, group_routes=False)
    assert len(exp_samples) == 6

    # Compare against alpha.library.compare_methods on the 4 built-in methods
    alpha_samples = [
        alpha.MethodSample(
            alpha.ActivitySample(
                track_id=s.track_index,
                group=s.group,
                name=None,
                started_at_utc=None,
                distance_m=5000.0,
                ascent_m=200.0,
                descent_m=0.0,
                moving_time_s=s.moving_time_s,
            ),
            {m: s.reference_moving_s[m] for m in alpha.SCENARIO_METHODS},
        )
        for s in exp_samples
    ]
    alpha_comp = alpha.compare_methods(alpha_samples)
    alpha_by_m = {m.method: m for m in alpha_comp.methods}

    exp_rep = compare_experimental_methods(
        exp_samples,
        require_approved("hikealong"),
        bootstrap_resamples=100,
        generated_at_utc="2026-12-17T10:00:00Z",
    )
    assert [r.method for r in exp_rep.rows] == [
        *alpha.SCENARIO_METHODS,
        *EXPERIMENTAL_METHODS,
    ]
    for row in exp_rep.rows:
        if not row.is_experimental:
            ref = alpha_by_m[row.method]
            assert row.fitted_multiplier == pytest.approx(ref.multiplier, rel=1e-12)
            assert ref.validation is not None
            assert row.validated_median_abs_error == pytest.approx(
                ref.validation.median_abs_error, rel=1e-12
            )
            assert row.validated_max_abs_error == pytest.approx(
                ref.validation.max_abs_error, rel=1e-12
            )

    assert len(exp_rep.gradient_strata) >= 1
    assert sum(s.count for s in exp_rep.gradient_strata) == 6
    assert exp_rep.tobler_rejected is None

    text = format_experimental_text(exp_rep)
    assert "munter" in text
    assert "campbell_2019_10" in text
    md = format_experimental_markdown([exp_rep])
    assert "Munter & Campbell 2019" in md
    assert "Gradient-stratified" in md
    assert "Private Experiment Trail" not in md
    assert "47.0000" not in md


def test_tobler_rejected_tracks_still_evaluated_for_other_methods() -> None:
    # A synthetic track with a >100% slope bin, which Tobler rejects (ALPHA >= 0.6.0)
    start = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1"><trk><name>Spiked</name><trkseg>',
    ]
    for i in range(320):
        lat = 47.5 + i * 0.000125
        ele = 800.0 + i * 0.4 + (150.0 if i >= 160 else 0.0)
        ts = (start + timedelta(seconds=i * 10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines.append(
            f'<trkpt lat="{lat:.6f}" lon="11.100000">'
            f"<ele>{ele:.1f}</ele><time>{ts}</time></trkpt>"
        )
    lines.extend(["</trkseg></trk></gpx>"])
    spiked_gpx = "\n".join(lines).encode("utf-8")

    samples = collect_experimental_samples([("spiked.gpx", spiked_gpx)])
    assert len(samples) == 1
    s = samples[0]
    assert s.tobler_rejected is True
    assert "tobler" not in s.reference_moving_s
    assert "din33466" in s.reference_moving_s
    assert "campbell_2019_10" in s.reference_moving_s
    assert "munter" in s.reference_moving_s

    rep = compare_experimental_methods(samples, require_approved("hikealong"))
    assert rep.tobler_rejected is not None
    assert rep.tobler_rejected.rejected_count == 1
    md = format_experimental_markdown([rep])
    assert "Tobler-rejected tracks" in md


def test_cli_experiment_methods_gates_and_output(tmp_path: Path) -> None:
    data_dir = tmp_path / "raw"
    cache_dir = tmp_path / "cache"
    report_out = tmp_path / "exp.md"

    assert main(["experiment-methods", "hikr_kaggle", "--data-dir", str(data_dir)]) == 2
    assert main(["experiment-methods", "hikealong", "--data-dir", str(data_dir)]) == 2

    target = data_dir / "hikealong"
    target.mkdir(parents=True)
    for i in range(6):
        (target / f"r{i}.gpx").write_bytes(
            _make_gpx(lat0=47.0 + i * 0.2, lon0=11.0 + i * 0.2, ele_step=0.2 + i * 0.25)
        )

    rc = main(
        [
            "experiment-methods",
            "hikealong",
            "--data-dir",
            str(data_dir),
            "--cache-dir",
            str(cache_dir),
            "--elevation",
            "recorded",
            "--report-out",
            str(report_out),
        ]
    )
    assert rc == 0
    assert report_out.is_file()


def test_ranking_uses_only_tracks_every_method_could_estimate() -> None:
    """A method refused on the hardest tracks must not win by skipping them."""
    common_methods = (*alpha.SCENARIO_METHODS, *EXPERIMENTAL_METHODS)

    def sample(
        i: int, group: int, skip_tobler: bool, bad: bool
    ) -> ExperimentalTrackSample:
        refs = {m: 3600.0 * (1.05 if i % 2 else 0.95) for m in common_methods}
        if bad:  # every method is far off on these tracks
            refs = {m: v * 10.0 for m, v in refs.items()}
        if skip_tobler:
            del refs["tobler"]
        return ExperimentalTrackSample(
            track_index=i,
            group=group,
            moving_time_s=3600.0,
            warning_codes=(),
            reference_moving_s=refs,
            tobler_rejected=skip_tobler,
        )

    samples = [sample(i, i % 6, False, False) for i in range(12)]
    samples += [sample(100 + i, i % 6, True, True) for i in range(6)]
    rep = compare_experimental_methods(samples, require_approved("hikealong"))
    assert rep.ranked_count == 12
    # On the common tracks every method has the same error: all tie, so
    # tobler is not singled out as it was when ranked on its own tracks.
    assert set(rep.lowest_methods) == set(common_methods)
    md = format_experimental_markdown([rep])
    assert "on the 12 tracks every method could estimate" in md
