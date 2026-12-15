"""Offline tests for DEM elevation replacement using synthetic GeoTIFFs."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from alpha_dataset.benchmarks import ELEVATION_SPIKE_WARNING
from alpha_dataset.dem import DemTileSampler, cop30_tile_key, cop30_tile_url
from alpha_dataset.screening import screen_bytes


def _write_synthetic_cop30_tile(cache_dir: Path, tile_key: str) -> Path:
    """Create a 1x1-degree synthetic DEM GeoTIFF sloping smoothly north."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"Copernicus_DSM_COG_10_{tile_key}_DEM.tif"
    # 100x100 grid over [47.0..48.0] N, [11.0..12.0] E (0.01 deg per pixel).
    # Row 0 is lat=48.0 (top), row 99 is lat=47.0 (bottom).
    height, width = 100, 100
    lat_centers = 48.0 - (np.arange(height) + 0.5) * 0.01
    # Smooth linear ramp: 500 m at lat=47.0 up to 1500 m at lat=48.0.
    ramp = 500.0 + (lat_centers - 47.0) * 1000.0
    data = np.broadcast_to(ramp[:, None], (height, width)).astype(np.float32)

    transform = from_origin(11.0, 48.0, 0.01, 0.01)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=transform,
        nodata=-32768.0,
    ) as dst:
        dst.write(data, 1)
    return path


def _make_spiked_gpx() -> bytes:
    """Build a synthetic hike GPX with a severe 500 m GPS elevation spike."""
    start = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1"><trk><name>Spiked Hike</name><trkseg>',
    ]
    for i in range(300):
        lat = 47.20 + i * 0.000125
        ele = 700.0 + i * 0.5
        if i == 150:
            ele += 500.0  # severe GPS spike (50 m/s vertical)
        ts = (start + timedelta(seconds=i * 10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines.append(
            f'<trkpt lat="{lat:.6f}" lon="11.500000">'
            f"<ele>{ele:.1f}</ele><time>{ts}</time></trkpt>"
        )
    lines.extend(["</trkseg></trk></gpx>"])
    return "\n".join(lines).encode("utf-8")


def test_cop30_tile_key_and_url() -> None:
    assert cop30_tile_key(33.805, -84.145) == "N33_00_W085_00"
    assert cop30_tile_key(47.5, 11.1) == "N47_00_E011_00"
    assert cop30_tile_key(-12.3, -77.1) == "S13_00_W078_00"
    assert (
        cop30_tile_url("N33_00_W085_00")
        == "https://copernicus-dem-30m.s3.amazonaws.com/"
        "Copernicus_DSM_COG_10_N33_00_W085_00_DEM/"
        "Copernicus_DSM_COG_10_N33_00_W085_00_DEM.tif"
    )


def test_dem_sampler_removes_gps_elevation_spike_offline(tmp_path: Path) -> None:
    _write_synthetic_cop30_tile(tmp_path, "N47_00_E011_00")
    gpx = _make_spiked_gpx()

    recorded = screen_bytes([("spiked.gpx", gpx)])
    assert recorded.warning_counts.get(ELEVATION_SPIKE_WARNING, 0) == 1

    with DemTileSampler(tmp_path, allow_download=False) as sampler:
        # Check bilinear interpolation accuracy on the linear ramp
        assert sampler.sample_point(47.5, 11.5) == pytest.approx(1000.0, abs=0.5)
        # Missing tile returns NaN, never 0
        assert np.isnan(sampler.sample_point(10.5, 10.5))

        dem_report = screen_bytes(
            [("spiked.gpx", gpx)],
            elevation_replacer=sampler.replace_track_elevation,
        )

    assert dem_report.warning_counts.get(ELEVATION_SPIKE_WARNING, 0) == 0
    assert len(dem_report.eligible) == 1
    assert dem_report.eligible[0].ascent_m < recorded.eligible[0].ascent_m
