"""Phase 5 independent FIT reader verification via ``garmin-fit-sdk``.

Strictly isolated in this module per gpx_model ADR-041 (enforced by
``tests/test_architecture.py``). Core tests and GPX benchmarks never require
``garmin-fit-sdk``; install the optional ``fit-check`` extra to run live
cross-checks against Garmin's reference decoder.

All reported results are strictly coordinate-free and path-free (counts and
worst-case numeric deltas only).
"""

import contextlib
import gzip
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from alpha_dataset.alpha_api import alpha

SEMICIRCLES_TO_DEG = 180.0 / float(1 << 31)
_TIMER_STOP_EVENTS = frozenset({"stop", "stop_all", "stop_disable", "stop_disable_all"})


@dataclass(frozen=True)
class FitCheckTolerances:
    """Numeric tolerances for comparing ALPHA's FIT reader to Garmin's SDK."""

    lat_lon_deg: float = 1e-6
    elevation_m: float = 0.5
    timestamp_s: float = 1.0


@dataclass(frozen=True)
class SdkReferenceTrack:
    """Reference arrays decoded by ``garmin_fit_sdk`` for one FIT file."""

    lat_deg: np.ndarray[Any, np.dtype[np.float64]]
    lon_deg: np.ndarray[Any, np.dtype[np.float64]]
    ele_m: np.ndarray[Any, np.dtype[np.float64]]
    time_utc_s: np.ndarray[Any, np.dtype[np.float64]]
    segment_count: int


@dataclass(frozen=True)
class FitCheckOutcome:
    """Coordinate-free cross-check result for one FIT file."""

    status: str  # "ok", "mismatch", "alpha_error", "sdk_error"
    alpha_points: int
    sdk_points: int
    alpha_segments: int
    sdk_segments: int
    max_lat_diff_deg: float | None = None
    max_lon_diff_deg: float | None = None
    max_ele_diff_m: float | None = None
    max_time_diff_s: float | None = None
    mismatch_reasons: tuple[str, ...] = ()
    error_code: str | None = None


@dataclass(frozen=True)
class FitCheckSummary:
    """Aggregate cross-check summary across a collection of FIT files."""

    alpha_version: str
    algorithm_version: str
    checked_at_utc: str
    files_seen: int
    ok_count: int
    mismatch_count: int
    alpha_error_count: int
    sdk_error_count: int
    max_lat_diff_deg: float | None
    max_lon_diff_deg: float | None
    max_ele_diff_m: float | None
    max_time_diff_s: float | None
    mismatch_reasons: dict[str, int]
    alpha_error_codes: dict[str, int]


def decode_with_garmin_sdk(raw: bytes) -> SdkReferenceTrack:
    """Decode FIT bytes with the optional ``garmin_fit_sdk`` reference decoder."""
    try:
        import garmin_fit_sdk
    except ImportError as exc:  # pragma: no cover - optional extra
        raise RuntimeError(
            "garmin-fit-sdk is not installed. "
            "Install the optional extra: pip install -e '.[fit-check]'"
        ) from exc

    stream = garmin_fit_sdk.Stream.from_byte_array(bytearray(raw))
    decoder = garmin_fit_sdk.Decoder(stream)
    messages, errors = decoder.read()
    if errors:
        raise ValueError(f"garmin_fit_sdk decode errors: {errors[0]}")

    stop_times_s: list[float] = []
    for event in messages.get("event_mesgs", []):
        if event.get("event") != "timer":
            continue
        event_type = str(event.get("event_type", "")).lower()
        ts = event.get("timestamp")
        if event_type in _TIMER_STOP_EVENTS and isinstance(ts, datetime):
            stop_times_s.append(ts.timestamp())
    stop_times_s.sort()

    lats: list[float] = []
    lons: list[float] = []
    eles: list[float] = []
    times: list[float] = []
    for rec in messages.get("record_mesgs", []):
        raw_lat = rec.get("position_lat")
        raw_lon = rec.get("position_long")
        if raw_lat is None or raw_lon is None:
            continue
        lats.append(float(raw_lat) * SEMICIRCLES_TO_DEG)
        lons.append(float(raw_lon) * SEMICIRCLES_TO_DEG)

        alt = rec.get("enhanced_altitude")
        if alt is None:
            alt = rec.get("altitude")
        eles.append(float("nan") if alt is None else float(alt))

        ts = rec.get("timestamp")
        if isinstance(ts, datetime):
            times.append(ts.timestamp())
        else:
            times.append(float("nan"))

    # Count distinct timer segments separated by timer stop events between points.
    segment_count = 1 if lats else 0
    if lats and stop_times_s:
        valid_times = [t for t in times if not np.isnan(t)]
        if len(valid_times) >= 2:
            t_min, t_max = valid_times[0], valid_times[-1]
            interior_stops = [t for t in stop_times_s if t_min < t < t_max]
            segment_count = 1 + len(interior_stops)

    return SdkReferenceTrack(
        lat_deg=np.asarray(lats, dtype=np.float64),
        lon_deg=np.asarray(lons, dtype=np.float64),
        ele_m=np.asarray(eles, dtype=np.float64),
        time_utc_s=np.asarray(times, dtype=np.float64),
        segment_count=segment_count,
    )


def _max_valid_diff(
    a: np.ndarray[Any, np.dtype[np.float64]],
    b: np.ndarray[Any, np.dtype[np.float64]],
) -> tuple[float | None, bool]:
    """Return ``(max_abs_diff, nan_mask_mismatch)`` for two equal-length arrays."""
    nan_a = np.isnan(a)
    nan_b = np.isnan(b)
    mask_mismatch = bool(np.any(nan_a != nan_b))
    valid = ~nan_a & ~nan_b
    if not np.any(valid):
        return None, mask_mismatch
    return float(np.max(np.abs(a[valid] - b[valid]))), mask_mismatch


def cross_check_fit_bytes(
    raw: bytes,
    file_name: str = "activity.fit",
    *,
    tolerances: FitCheckTolerances | None = None,
    sdk_decoder: Any = None,
) -> FitCheckOutcome:
    """Compare ``alpha.read_file`` against ``garmin_fit_sdk`` on one FIT payload."""
    tol = tolerances or FitCheckTolerances()
    decode_fn = sdk_decoder if sdk_decoder is not None else decode_with_garmin_sdk

    try:
        sdk_track: SdkReferenceTrack = decode_fn(raw)
    except Exception as exc:
        return FitCheckOutcome(
            status="sdk_error",
            alpha_points=0,
            sdk_points=0,
            alpha_segments=0,
            sdk_segments=0,
            error_code=type(exc).__name__,
        )

    try:
        doc = alpha.read_file(raw, file_name)
    except alpha.GpxReadError as exc:
        return FitCheckOutcome(
            status="alpha_error",
            alpha_points=0,
            sdk_points=int(sdk_track.lat_deg.size),
            alpha_segments=0,
            sdk_segments=sdk_track.segment_count,
            error_code=str(exc.code),
        )

    if not doc.tracks:
        alpha_points = 0
        alpha_segments = 0
        if sdk_track.lat_deg.size == 0:
            return FitCheckOutcome(
                status="ok",
                alpha_points=0,
                sdk_points=0,
                alpha_segments=0,
                sdk_segments=sdk_track.segment_count,
            )
        return FitCheckOutcome(
            status="mismatch",
            alpha_points=alpha_points,
            sdk_points=int(sdk_track.lat_deg.size),
            alpha_segments=alpha_segments,
            sdk_segments=sdk_track.segment_count,
            mismatch_reasons=("point_count_mismatch",),
        )

    track = doc.tracks[0].track
    alpha_points = int(track.lat_deg.size)
    sdk_points = int(sdk_track.lat_deg.size)
    alpha_segments = int(np.unique(track.source_segment).size) if alpha_points else 0
    sdk_segments = sdk_track.segment_count

    reasons: list[str] = []
    if alpha_points != sdk_points:
        reasons.append("point_count_mismatch")
        return FitCheckOutcome(
            status="mismatch",
            alpha_points=alpha_points,
            sdk_points=sdk_points,
            alpha_segments=alpha_segments,
            sdk_segments=sdk_segments,
            mismatch_reasons=tuple(reasons),
        )

    lat_diff, lat_nan_diff = _max_valid_diff(track.lat_deg, sdk_track.lat_deg)
    lon_diff, lon_nan_diff = _max_valid_diff(track.lon_deg, sdk_track.lon_deg)
    ele_diff, ele_nan_diff = _max_valid_diff(track.ele_raw_m, sdk_track.ele_m)
    time_diff, time_nan_diff = _max_valid_diff(track.time_utc_s, sdk_track.time_utc_s)

    if lat_nan_diff or (lat_diff is not None and lat_diff > tol.lat_lon_deg):
        reasons.append("lat_exceeds_tolerance")
    if lon_nan_diff or (lon_diff is not None and lon_diff > tol.lat_lon_deg):
        reasons.append("lon_exceeds_tolerance")
    if ele_nan_diff or (ele_diff is not None and ele_diff > tol.elevation_m):
        reasons.append("elevation_exceeds_tolerance")
    if time_nan_diff or (time_diff is not None and time_diff > tol.timestamp_s):
        reasons.append("timestamp_exceeds_tolerance")
    if alpha_segments != sdk_segments:
        reasons.append("segment_count_mismatch")

    return FitCheckOutcome(
        status="mismatch" if reasons else "ok",
        alpha_points=alpha_points,
        sdk_points=sdk_points,
        alpha_segments=alpha_segments,
        sdk_segments=sdk_segments,
        max_lat_diff_deg=lat_diff,
        max_lon_diff_deg=lon_diff,
        max_ele_diff_m=ele_diff,
        max_time_diff_s=time_diff,
        mismatch_reasons=tuple(reasons),
    )


def _max_opt(current: float | None, candidate: float | None) -> float | None:
    if candidate is None:
        return current
    if current is None:
        return candidate
    return max(current, candidate)


def cross_check_fit_files(
    items: Iterable[tuple[str, bytes]],
    *,
    tolerances: FitCheckTolerances | None = None,
    sdk_decoder: Any = None,
    checked_at_utc: str | None = None,
) -> FitCheckSummary:
    """Cross-check a stream of ``(file_name, bytes)`` FIT files."""
    timestamp = (
        checked_at_utc
        if checked_at_utc is not None
        else datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    files_seen = 0
    ok_count = 0
    mismatch_count = 0
    alpha_error_count = 0
    sdk_error_count = 0
    max_lat: float | None = None
    max_lon: float | None = None
    max_ele: float | None = None
    max_time: float | None = None
    mismatch_reasons: Counter[str] = Counter()
    alpha_error_codes: Counter[str] = Counter()

    for file_name, raw in items:
        files_seen += 1
        outcome = cross_check_fit_bytes(
            raw, file_name, tolerances=tolerances, sdk_decoder=sdk_decoder
        )
        if outcome.status == "ok":
            ok_count += 1
        elif outcome.status == "mismatch":
            mismatch_count += 1
            for reason in outcome.mismatch_reasons:
                mismatch_reasons[reason] += 1
        elif outcome.status == "alpha_error":
            alpha_error_count += 1
            if outcome.error_code:
                alpha_error_codes[outcome.error_code] += 1
        else:
            sdk_error_count += 1

        max_lat = _max_opt(max_lat, outcome.max_lat_diff_deg)
        max_lon = _max_opt(max_lon, outcome.max_lon_diff_deg)
        max_ele = _max_opt(max_ele, outcome.max_ele_diff_m)
        max_time = _max_opt(max_time, outcome.max_time_diff_s)

    return FitCheckSummary(
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        checked_at_utc=timestamp,
        files_seen=files_seen,
        ok_count=ok_count,
        mismatch_count=mismatch_count,
        alpha_error_count=alpha_error_count,
        sdk_error_count=sdk_error_count,
        max_lat_diff_deg=max_lat,
        max_lon_diff_deg=max_lon,
        max_ele_diff_m=max_ele,
        max_time_diff_s=max_time,
        mismatch_reasons=dict(sorted(mismatch_reasons.items())),
        alpha_error_codes=dict(sorted(alpha_error_codes.items())),
    )


def iter_fit_files(directory: Path) -> Iterable[tuple[str, bytes]]:
    """Yield ``(file_name, bytes)`` for ``.fit`` and ``.fit.gz`` files."""
    paths = sorted(
        p
        for p in directory.rglob("*")
        if p.is_file()
        and (p.name.lower().endswith(".fit") or p.name.lower().endswith(".fit.gz"))
    )
    for path in paths:
        raw = path.read_bytes()
        if path.name.lower().endswith(".fit.gz"):
            with contextlib.suppress(OSError):
                raw = gzip.decompress(raw)
            yield path.name[:-3], raw
        else:
            yield path.name, raw


def _fmt_float(val: float | None, fmt: str) -> str:
    return "n/a" if val is None else format(val, fmt)


def format_fit_check_text(summary: FitCheckSummary) -> str:
    """Format a concise aggregate terminal summary of FIT cross-checks."""
    lines = [
        f"ALPHA:         {summary.alpha_version} "
        f"(algorithm {summary.algorithm_version})",
        f"Files checked: {summary.files_seen}",
        f"OK:            {summary.ok_count}",
        f"Mismatches:    {summary.mismatch_count}",
        f"ALPHA errors:  {summary.alpha_error_count}",
        f"SDK errors:    {summary.sdk_error_count}",
        f"Max |dLat|:    {_fmt_float(summary.max_lat_diff_deg, '.2e')} deg",
        f"Max |dLon|:    {_fmt_float(summary.max_lon_diff_deg, '.2e')} deg",
        f"Max |dEle|:    {_fmt_float(summary.max_ele_diff_m, '.3f')} m",
        f"Max |dTime|:   {_fmt_float(summary.max_time_diff_s, '.3f')} s",
    ]
    if summary.mismatch_reasons:
        lines.append("Mismatch reasons:")
        for reason, count in summary.mismatch_reasons.items():
            lines.append(f"  {reason}: {count}")
    if summary.alpha_error_codes:
        lines.append("ALPHA error codes:")
        for code, count in summary.alpha_error_codes.items():
            lines.append(f"  {code}: {count}")
    return "\n".join(lines)


def format_fit_check_markdown(summary: FitCheckSummary) -> str:
    """Render an aggregate-only Markdown FIT cross-check report."""
    lines = [
        "# Independent FIT Reader Verification Report",
        "",
        "Cross-checks `alpha.library.read_file` against `garmin-fit-sdk` "
        "(isolated in `alpha_dataset.fit_check` per ADR-041).",
        "Contains no coordinates, file names, or individual activity records.",
        "",
        f"- **Checked (UTC):** {summary.checked_at_utc}",
        f"- **ALPHA version:** `{summary.alpha_version}` "
        f"(algorithm `{summary.algorithm_version}`)",
        "",
        "## Aggregate outcome counts",
        "",
        "| Metric | Count |",
        "|---|---:|",
        f"| FIT files checked | {summary.files_seen} |",
        f"| Matching (`ok`) | {summary.ok_count} |",
        f"| Mismatches | {summary.mismatch_count} |",
        f"| ALPHA read errors | {summary.alpha_error_count} |",
        f"| Reference SDK errors | {summary.sdk_error_count} |",
        "",
        "## Worst-case numeric deltas across matched files",
        "",
        "| Field | Max absolute delta |",
        "|---|---:|",
        f"| Latitude (deg) | {_fmt_float(summary.max_lat_diff_deg, '.2e')} |",
        f"| Longitude (deg) | {_fmt_float(summary.max_lon_diff_deg, '.2e')} |",
        f"| Elevation (m) | {_fmt_float(summary.max_ele_diff_m, '.3f')} |",
        f"| Timestamp (s) | {_fmt_float(summary.max_time_diff_s, '.3f')} |",
        "",
    ]
    if summary.mismatch_reasons:
        lines.extend(["## Mismatch reasons", "", "| Reason | Count |", "|---|---:|"])
        for reason, count in summary.mismatch_reasons.items():
            lines.append(f"| `{reason}` | {count} |")
        lines.append("")
    return "\n".join(lines)
