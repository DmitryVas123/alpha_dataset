"""Tests for the local JSON summary cache and aggregate quality report."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from alpha_dataset.cache import load_screening_cache, save_screening_cache
from alpha_dataset.manifest import require_approved
from alpha_dataset.quality_report import format_quality_markdown, summarize_quality
from alpha_dataset.screening import screen_bytes


def _make_gpx(num_points: int = 250) -> bytes:
    start = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1"><trk><name>Private Track Name</name><trkseg>',
    ]
    for i in range(num_points):
        lat = 47.5000 + i * 0.00015
        ele = 900.0 + i * 1.2
        ts = (start + timedelta(seconds=i * 10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines.append(
            f'<trkpt lat="{lat:.6f}" lon="11.100000">'
            f"<ele>{ele:.1f}</ele><time>{ts}</time></trkpt>"
        )
    lines.extend(["</trkseg></trk></gpx>"])
    return "\n".join(lines).encode("utf-8")


def test_cache_roundtrip_and_no_sensitive_metadata(tmp_path: Path) -> None:
    report = screen_bytes([("secret_filename.gpx", _make_gpx())])
    cache_path = save_screening_cache(
        report,
        "hikealong",
        tmp_path,
        screened_at_utc="2026-12-14T15:00:00Z",
    )

    raw_text = cache_path.read_text(encoding="utf-8")
    assert "Private Track Name" not in raw_text
    assert "secret_filename" not in raw_text
    assert "47.5000" not in raw_text
    assert "11.1000" not in raw_text

    loaded = load_screening_cache("hikealong", tmp_path)
    assert loaded.dataset_id == "hikealong"
    assert loaded.screened_at_utc == "2026-12-14T15:00:00Z"
    assert loaded.report.files_seen == report.files_seen
    assert loaded.report.tracks_seen == report.tracks_seen
    assert loaded.report.tracks_missing_timestamps == 0
    assert loaded.report.tracks_missing_elevation == 0
    assert len(loaded.report.eligible) == 1

    orig = report.eligible[0]
    restored = loaded.report.eligible[0]
    assert restored.track_index == orig.track_index
    assert restored.point_count == orig.point_count
    assert restored.distance_m == pytest.approx(orig.distance_m)
    assert restored.ascent_m == pytest.approx(orig.ascent_m)
    assert restored.moving_time_s == pytest.approx(orig.moving_time_s)
    assert restored.method_sample is not None
    assert orig.method_sample is not None
    assert dict(restored.method_sample.reference_moving_s) == pytest.approx(
        dict(orig.method_sample.reference_moving_s)
    )


def test_cache_rejects_unknown_schema_version(tmp_path: Path) -> None:
    bad = tmp_path / "hikealong.json"
    bad.write_text(json.dumps({"schema_version": 999}), encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported cache schema_version"):
        load_screening_cache("hikealong", tmp_path)


def test_quality_report_markdown_is_aggregate_only() -> None:
    report = screen_bytes([("ok.gpx", _make_gpx()), ("bad.fit", b"junk")])
    summary = summarize_quality(
        report,
        require_approved("hikealong"),
        generated_at_utc="2026-12-14T15:00:00Z",
    )
    md = format_quality_markdown(summary)
    assert "HikeAlong log" in md
    assert "INVALID_FIT" in md
    assert "Distance (km)" in md
    assert "Private Track Name" not in md
    assert "47.5000" not in md
