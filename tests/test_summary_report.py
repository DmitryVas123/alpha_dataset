"""Offline tests for Phase 6 consolidated Markdown + JSON aggregate summary."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from alpha_dataset.cache import load_screening_cache, save_screening_cache
from alpha_dataset.cli import main
from alpha_dataset.manifest import require_approved
from alpha_dataset.screening import screen_bytes
from alpha_dataset.summary_report import (
    SUMMARY_SCHEMA_VERSION,
    build_benchmark_summary,
    format_summary_markdown,
    write_summary_json,
)


def _make_route_gpx(
    *,
    lat0: float,
    lon0: float,
    num_points: int = 320,
    ele_step: float = 0.6,
) -> bytes:
    start = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1"><trk><name>Hidden Hike Name</name><trkseg>',
    ]
    for i in range(num_points):
        lat = lat0 + i * 0.000125
        ele = 800.0 + i * ele_step
        ts = (start + timedelta(seconds=i * 10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines.append(
            f'<trkpt lat="{lat:.6f}" lon="{lon0:.6f}">'
            f"<ele>{ele:.1f}</ele><time>{ts}</time></trkpt>"
        )
    lines.extend(["</trkseg></trk></gpx>"])
    return "\n".join(lines).encode("utf-8")


def _build_synthetic_cache(cache_dir: Path) -> None:
    items = [
        (
            f"route_{i}.gpx",
            _make_route_gpx(
                lat0=47.0 + i * 0.2,
                lon0=11.0 + i * 0.2,
                num_points=320 + i * 25,
                ele_step=0.2 + i * 0.3,
            ),
        )
        for i in range(6)
    ]
    screened = screen_bytes(items, group_routes=True)
    save_screening_cache(
        screened,
        "hikealong",
        cache_dir,
        screened_at_utc="2026-12-15T10:00:00Z",
    )


def test_build_and_render_summary_is_aggregate_only(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    _build_synthetic_cache(cache_dir)
    cached = load_screening_cache("hikealong", cache_dir)
    entry = require_approved("hikealong")

    summary = build_benchmark_summary(
        cached,
        entry,
        n_trials=6,
        seed=42,
        generated_at_utc="2026-12-15T10:05:00Z",
    )
    assert summary.schema_version == SUMMARY_SCHEMA_VERSION
    assert summary.dataset_id == "hikealong"
    assert summary.quality.eligible_count == 6
    assert summary.methods_all.n_groups == 6
    assert summary.learning_curves.repeats.n_groups == 6

    md = format_summary_markdown(summary)
    assert "ALPHA Public Hike Benchmark Summary" in md
    assert "CC BY 4.0" in md
    assert "ADR-046" in md
    assert "Hidden Hike Name" not in md
    assert "47.0000" not in md

    json_path = write_summary_json(summary, tmp_path / "benchmark_summary.json")
    raw_json = json_path.read_text(encoding="utf-8")
    assert "Hidden Hike Name" not in raw_json
    assert "47.0000" not in raw_json
    parsed = json.loads(raw_json)
    assert parsed["schema_version"] == SUMMARY_SCHEMA_VERSION
    assert parsed["dataset_id"] == "hikealong"
    assert parsed["quality"]["eligible_count"] == 6


def test_cli_summary_gates_and_outputs(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    md_out = tmp_path / "out" / "benchmark_summary.md"
    json_out = tmp_path / "out" / "benchmark_summary.json"

    assert main(["summary", "hikr_kaggle", "--cache-dir", str(cache_dir)]) == 2
    assert main(["summary", "hikealong", "--cache-dir", str(cache_dir)]) == 2

    _build_synthetic_cache(cache_dir)
    rc = main(
        [
            "summary",
            "hikealong",
            "--cache-dir",
            str(cache_dir),
            "--trials",
            "5",
            "--md-out",
            str(md_out),
            "--json-out",
            str(json_out),
        ]
    )
    assert rc == 0
    assert md_out.is_file()
    assert json_out.is_file()
