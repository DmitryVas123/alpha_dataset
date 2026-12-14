"""End-to-end screening tests using synthetic in-memory GPX tracks."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from alpha_dataset.alpha_api import alpha
from alpha_dataset.cli import main
from alpha_dataset.screening import screen_bytes


def _synthetic_hike_gpx(
    *,
    num_points: int = 300,
    step_s: int = 10,
    with_timestamps: bool = True,
    with_elevation: bool = True,
) -> bytes:
    """Build a synthetic mountain hike GPX (~4.5 km, ~300 m ascent, 50 min)."""
    start = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
    lat0 = 47.5000
    lon0 = 11.1000
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1" creator="alpha-dataset-test">',
        "  <trk><name>Synthetic Hike</name><trkseg>",
    ]
    for i in range(num_points):
        # ~15 m north per step (~1.5 m/s), +1 m ascent per step
        lat = lat0 + i * 0.000135
        ele_xml = f"<ele>{800.0 + i * 1.0:.1f}</ele>" if with_elevation else ""
        if with_timestamps:
            ts = (start + timedelta(seconds=i * step_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
            time_xml = f"<time>{ts}</time>"
        else:
            time_xml = ""
        lines.append(
            f'    <trkpt lat="{lat:.6f}" lon="{lon0:.6f}">{ele_xml}{time_xml}</trkpt>'
        )
    lines.extend(["  </trkseg></trk>", "</gpx>"])
    return "\n".join(lines).encode("utf-8")


def test_screen_bytes_counts_eligible_rejections_and_errors() -> None:
    items = [
        ("ok.gpx", _synthetic_hike_gpx(with_timestamps=True, with_elevation=True)),
        ("no_time.gpx", _synthetic_hike_gpx(with_timestamps=False)),
        ("no_ele.gpx", _synthetic_hike_gpx(with_elevation=False)),
        ("broken.fit", b"not a fit file"),
    ]
    report = screen_bytes(items)

    assert report.alpha_version == alpha.__version__
    assert report.algorithm_version == alpha.ALGORITHM_VERSION
    assert report.files_seen == 4
    assert report.tracks_seen == 3
    assert report.tracks_missing_timestamps == 1
    assert report.tracks_missing_elevation == 1
    assert len(report.read_errors) == 1
    assert sum(report.rejection_reasons.values()) == 2
    assert len(report.eligible) == 1
    assert report.elapsed_seconds >= 0.0

    screened = report.eligible[0]
    assert screened.point_count == 300
    assert screened.distance_m > 4000.0
    assert screened.ascent_m > 250.0
    assert screened.moving_time_s > 2500.0
    assert screened.elapsed_time_s is not None
    assert screened.method_sample is not None
    assert set(screened.method_sample.reference_moving_s) == set(
        alpha.SCENARIO_METHODS
    )


def test_cli_status_and_dataset_gates(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    report_out = tmp_path / "reports" / "hikealong_quality.md"
    assert main(["status"]) == 0
    # Rejected dataset is blocked by the licence gate.
    assert main(["screen", "hikr_kaggle", "--data-dir", str(tmp_path)]) == 2
    assert main(["fetch", "hikr_kaggle", "--data-dir", str(tmp_path)]) == 2
    # Approved dataset with missing local directory fails cleanly.
    assert main(["screen", "hikealong", "--data-dir", str(tmp_path)]) == 2
    # Approved dataset with synthetic local GPX succeeds, writes cache & report.
    hikealong_dir = tmp_path / "hikealong"
    hikealong_dir.mkdir()
    (hikealong_dir / "synthetic.gpx").write_bytes(_synthetic_hike_gpx())
    rc = main(
        [
            "screen",
            "hikealong",
            "--data-dir",
            str(tmp_path),
            "--cache-dir",
            str(cache_dir),
            "--report-out",
            str(report_out),
        ]
    )
    assert rc == 0
    assert (cache_dir / "hikealong.json").is_file()
    md = report_out.read_text(encoding="utf-8")
    assert "Data-Quality Screening Report" in md
    assert "CC BY 4.0" in md
    assert "Synthetic Hike" not in md
