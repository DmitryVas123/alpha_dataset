"""DEM elevation replacement using Copernicus DEM GLO-30 GeoTIFF tiles.

Follows ALPHA ADR-012's sampling design while remaining strictly outside
internal ``alpha.*`` modules (ADR-045):
- Samples DEM elevation via bilinear interpolation at 20 m along-track knots
  (per source segment: first point, every >= 20 m displacement step, and last
  point) and linearly interpolates intermediate points along the track.
- Caches downloaded 1x1-degree Copernicus GLO-30 COG tiles in ``data/cache/dem/``
  (git-ignored); tests use synthetic local GeoTIFFs and never touch the network.
- Missing / out-of-coverage elevations are ``NaN``, never ``0``.
"""

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import numpy as np
import rasterio

from alpha_dataset import __version__
from alpha_dataset.alpha_api import alpha

COP30_BASE_URL = "https://copernicus-dem-30m.s3.amazonaws.com"
COP30_ATTRIBUTION = "Copernicus DEM GLO-30 (ESA / Airbus), https://registry.opendata.aws/copernicus-dem/"
DEFAULT_KNOT_SPACING_M = 20.0
_EARTH_RADIUS_M = 6_371_008.8
_USER_AGENT = f"alpha-dataset/{__version__} (public benchmark; DEM sampling)"


def cop30_tile_key(lat_deg: float, lon_deg: float) -> str:
    """Return the 1x1-degree Copernicus GLO-30 tile key for ``(lat, lon)``."""
    lat_floor = math.floor(lat_deg)
    lon_floor = math.floor(lon_deg)
    ns = "N" if lat_floor >= 0 else "S"
    ew = "E" if lon_floor >= 0 else "W"
    return f"{ns}{abs(lat_floor):02d}_00_{ew}{abs(lon_floor):03d}_00"


def cop30_tile_url(tile_key: str) -> str:
    """Return the public AWS Open Data URL for a Copernicus GLO-30 COG tile."""
    name = f"Copernicus_DSM_COG_10_{tile_key}_DEM"
    return f"{COP30_BASE_URL}/{name}/{name}.tif"


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * _EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def _bilinear_sample(dataset: Any, lat_deg: float, lon_deg: float) -> float:
    """Bilinearly interpolate elevation at ``(lat_deg, lon_deg)`` in ``dataset``."""
    # rasterio.index gives integer pixel; inverse transform gives continuous col, row
    # where pixel centres sit at (col + 0.5, row + 0.5).
    inv = ~dataset.transform
    col_f, row_f = inv @ (lon_deg, lat_deg)
    c = col_f - 0.5
    r = row_f - 0.5
    c0 = math.floor(c)
    r0 = math.floor(r)
    c1 = c0 + 1
    r1 = r0 + 1
    if c0 < 0 or r0 < 0 or c1 >= dataset.width or r1 >= dataset.height:
        return float("nan")

    window = rasterio.windows.Window(c0, r0, 2, 2)
    patch = dataset.read(1, window=window).astype(np.float64)
    nodata = dataset.nodata
    if nodata is not None:
        patch = np.where(patch == float(nodata), np.nan, patch)
    if np.any(np.isnan(patch)):
        return float("nan")

    dc = c - c0
    dr = r - r0
    top = (1.0 - dc) * patch[0, 0] + dc * patch[0, 1]
    bot = (1.0 - dc) * patch[1, 0] + dc * patch[1, 1]
    return float((1.0 - dr) * top + dr * bot)


def _select_knot_indices(
    lat_deg: np.ndarray[Any, np.dtype[np.float64]],
    lon_deg: np.ndarray[Any, np.dtype[np.float64]],
    source_segment: np.ndarray[Any, np.dtype[np.int32]],
    spacing_m: float,
) -> list[int]:
    """Select 20 m displacement knots per source segment (ADR-012)."""
    n = int(lat_deg.size)
    if n == 0:
        return []
    knots: list[int] = []
    seg_start = 0
    while seg_start < n:
        seg_id = int(source_segment[seg_start])
        seg_end = seg_start + 1
        while seg_end < n and int(source_segment[seg_end]) == seg_id:
            seg_end += 1

        knots.append(seg_start)
        last_lat = float(lat_deg[seg_start])
        last_lon = float(lon_deg[seg_start])
        for idx in range(seg_start + 1, seg_end - 1):
            cur_lat = float(lat_deg[idx])
            cur_lon = float(lon_deg[idx])
            if np.isnan(cur_lat) or np.isnan(cur_lon):
                continue
            if _haversine_m(last_lat, last_lon, cur_lat, cur_lon) >= spacing_m:
                knots.append(idx)
                last_lat = cur_lat
                last_lon = cur_lon
        if seg_end - 1 != seg_start:
            knots.append(seg_end - 1)
        seg_start = seg_end
    return knots


@dataclass
class DemTileSampler:
    """Local GeoTIFF DEM tile cache and 20 m knot bilinear sampler."""

    cache_dir: Path
    allow_download: bool = True
    knot_spacing_m: float = DEFAULT_KNOT_SPACING_M
    timeout_s: float = 30.0

    def __post_init__(self) -> None:
        self._open_tiles: dict[str, Any] = {}
        self._missing_tiles: set[str] = set()

    def close(self) -> None:
        for ds in self._open_tiles.values():
            ds.close()
        self._open_tiles.clear()

    def __enter__(self) -> "DemTileSampler":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _tile_path(self, tile_key: str) -> Path:
        return self.cache_dir / f"Copernicus_DSM_COG_10_{tile_key}_DEM.tif"

    def _get_dataset(self, tile_key: str) -> Any | None:
        if tile_key in self._open_tiles:
            return self._open_tiles[tile_key]
        if tile_key in self._missing_tiles:
            return None

        path = self._tile_path(tile_key)
        if not path.is_file():
            if not self.allow_download:
                self._missing_tiles.add(tile_key)
                return None
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            url = cop30_tile_url(tile_key)
            req = Request(url, headers={"User-Agent": _USER_AGENT})
            try:
                with urlopen(req, timeout=self.timeout_s) as resp:
                    path.write_bytes(resp.read())
            except (HTTPError, URLError, TimeoutError, OSError):
                self._missing_tiles.add(tile_key)
                return None

        ds = rasterio.open(path)
        self._open_tiles[tile_key] = ds
        return ds

    def sample_point(self, lat_deg: float, lon_deg: float) -> float:
        """Sample DEM elevation (m) at one ``(lat_deg, lon_deg)`` coordinate."""
        if np.isnan(lat_deg) or np.isnan(lon_deg):
            return float("nan")
        key = cop30_tile_key(lat_deg, lon_deg)
        ds = self._get_dataset(key)
        if ds is None:
            return float("nan")
        return _bilinear_sample(ds, lat_deg, lon_deg)

    def replace_track_elevation(self, track: alpha.Track) -> alpha.Track:
        """Return a copy of ``track`` with ``ele_raw_m`` sampled from the DEM."""
        n = int(track.lat_deg.size)
        if n == 0:
            return track

        knots = _select_knot_indices(
            track.lat_deg, track.lon_deg, track.source_segment, self.knot_spacing_m
        )
        knot_vals = np.array(
            [
                self.sample_point(float(track.lat_deg[i]), float(track.lon_deg[i]))
                for i in knots
            ],
            dtype=np.float64,
        )

        # Interpolate linearly along cumulative index within each source segment.
        dem_ele = np.full(n, np.nan, dtype=np.float64)
        for k_pos, idx in enumerate(knots):
            dem_ele[idx] = knot_vals[k_pos]

        for k_pos in range(len(knots) - 1):
            i0 = knots[k_pos]
            i1 = knots[k_pos + 1]
            if int(track.source_segment[i0]) != int(track.source_segment[i1]):
                continue
            v0 = dem_ele[i0]
            v1 = dem_ele[i1]
            if np.isnan(v0) or np.isnan(v1) or i1 - i0 <= 1:
                continue
            steps = i1 - i0
            for offset in range(1, steps):
                frac = offset / steps
                dem_ele[i0 + offset] = (1.0 - frac) * v0 + frac * v1

        return alpha.Track(
            name=track.name,
            kind=track.kind,
            kind_inferred_by=track.kind_inferred_by,
            elevation_source=track.elevation_source,
            elevation_source_inferred_by=track.elevation_source_inferred_by,
            activity_type=track.activity_type,
            lat_deg=track.lat_deg,
            lon_deg=track.lon_deg,
            ele_raw_m=dem_ele,
            time_utc_s=track.time_utc_s,
            source_segment=track.source_segment,
        )
