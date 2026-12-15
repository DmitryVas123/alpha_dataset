"""Pure screening of GPX/FIT tracks through ``alpha.library``.

Tracks are read as raw bytes, analysed deterministically, and reduced to
coordinate-free metrics and rejection counts. Nothing is silently dropped:
every read error and ``sample_from_summary`` rejection reason is counted.
"""

import contextlib
import gzip
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from alpha_dataset.alpha_api import alpha

SUPPORTED_SUFFIXES = (".gpx", ".fit")


@dataclass(frozen=True)
class ScreenedTrack:
    """Coordinate-free summary of one eligible recorded track."""

    track_index: int
    point_count: int
    distance_m: float
    ascent_m: float
    descent_m: float
    moving_time_s: float
    elapsed_time_s: float | None
    stopped_time_s: float | None
    warning_codes: tuple[str, ...]
    sample: alpha.ActivitySample
    method_sample: alpha.MethodSample | None


@dataclass(frozen=True)
class ScreeningReport:
    """Aggregate screening counts and eligible samples (no coordinates or paths)."""

    alpha_version: str
    algorithm_version: str
    files_seen: int
    tracks_seen: int
    tracks_missing_timestamps: int
    tracks_missing_elevation: int
    read_errors: dict[str, int]
    rejection_reasons: dict[str, int]
    warning_counts: dict[str, int]
    eligible: tuple[ScreenedTrack, ...]
    elapsed_seconds: float = 0.0
    route_grouped: bool = False


def _apply_route_groups(
    eligible: list[ScreenedTrack],
    tracks_for_grouping: list[tuple[int, alpha.Track]],
    params: alpha.RouteGroupParams | None,
) -> list[ScreenedTrack]:
    """Assign coordinate-free integer group IDs via ``alpha.route_groups``."""
    groups = alpha.route_groups(tracks_for_grouping, params=params)
    group_by_track: dict[int, int] = {}
    for group_id, route_group in enumerate(groups, start=1):
        for member in route_group.members:
            group_by_track[member.track_id] = group_id

    regrouped: list[ScreenedTrack] = []
    for item in eligible:
        assigned = group_by_track.get(item.track_index, item.track_index)
        new_sample = alpha.ActivitySample(
            track_id=item.sample.track_id,
            group=assigned,
            name=item.sample.name,
            started_at_utc=item.sample.started_at_utc,
            distance_m=item.sample.distance_m,
            ascent_m=item.sample.ascent_m,
            descent_m=item.sample.descent_m,
            moving_time_s=item.sample.moving_time_s,
            effort=item.sample.effort,
        )
        new_method_sample = (
            alpha.MethodSample(new_sample, item.method_sample.reference_moving_s)
            if item.method_sample is not None
            else None
        )
        regrouped.append(
            ScreenedTrack(
                track_index=item.track_index,
                point_count=item.point_count,
                distance_m=item.distance_m,
                ascent_m=item.ascent_m,
                descent_m=item.descent_m,
                moving_time_s=item.moving_time_s,
                elapsed_time_s=item.elapsed_time_s,
                stopped_time_s=item.stopped_time_s,
                warning_codes=item.warning_codes,
                sample=new_sample,
                method_sample=new_method_sample,
            )
        )
    return regrouped


def screen_bytes(
    items: Iterable[tuple[str, bytes]],
    *,
    analysis_params: alpha.AnalysisParams | None = None,
    baseline_params: alpha.BaselineParams | None = None,
    group_routes: bool = False,
    route_group_params: alpha.RouteGroupParams | None = None,
    elevation_replacer: Callable[[alpha.Track], alpha.Track] | None = None,
) -> ScreeningReport:
    """Screen ``(file_name, raw_bytes)`` pairs using ``alpha.library``.

    Each track gets a sequential integer id and its own group by default;
    pass ``group_routes=True`` to assign repeat-route group IDs via
    ``alpha.route_groups`` before discarding coordinates.
    """
    t0 = time.perf_counter()
    read_errors: Counter[str] = Counter()
    rejection_reasons: Counter[str] = Counter()
    warning_counts: Counter[str] = Counter()
    eligible: list[ScreenedTrack] = []
    tracks_for_grouping: list[tuple[int, alpha.Track]] = []

    files_seen = 0
    tracks_seen = 0
    tracks_missing_timestamps = 0
    tracks_missing_elevation = 0
    next_id = 1
    reference_din = alpha.din_assumptions()

    for file_name, raw in items:
        files_seen += 1
        try:
            document = alpha.read_file(raw, file_name)
        except alpha.GpxReadError as exc:
            read_errors[str(exc.code)] += 1
            continue

        if not document.tracks:
            rejection_reasons["empty_document"] += 1
            continue

        for source_track in document.tracks:
            tracks_seen += 1
            track = source_track.track
            if elevation_replacer is not None:
                track = elevation_replacer(track)
            if bool(np.all(np.isnan(track.time_utc_s))):
                tracks_missing_timestamps += 1
            if bool(np.all(np.isnan(track.ele_raw_m))):
                tracks_missing_elevation += 1

            analysis = alpha.analyse(track, params=analysis_params)
            codes = tuple(str(w.code) for w in analysis.warnings)
            for code in codes:
                warning_counts[code] += 1

            sample_or_reason = alpha.sample_from_summary(
                analysis.summary,
                track_id=next_id,
                group=next_id,
                params=baseline_params,
            )
            if isinstance(sample_or_reason, str):
                rejection_reasons[sample_or_reason] += 1
                continue

            try:
                ref_times = alpha.method_reference_times(
                    alpha.method_inputs(analysis), reference_din
                )
                method_sample: alpha.MethodSample | None = alpha.MethodSample(
                    sample_or_reason, ref_times
                )
            except Exception as exc:  # pragma: no cover - incomplete profiles
                rejection_reasons[f"method_inputs:{type(exc).__name__}"] += 1
                method_sample = None

            summary = analysis.summary
            assert summary.ascent_m is not None
            assert summary.descent_m is not None
            assert summary.moving_time_s is not None

            eligible.append(
                ScreenedTrack(
                    track_index=next_id,
                    point_count=int(track.lat_deg.size),
                    distance_m=summary.distance_m,
                    ascent_m=summary.ascent_m,
                    descent_m=summary.descent_m,
                    moving_time_s=summary.moving_time_s,
                    elapsed_time_s=summary.elapsed_time_s,
                    stopped_time_s=summary.stopped_time_s,
                    warning_codes=codes,
                    sample=sample_or_reason,
                    method_sample=method_sample,
                )
            )
            if group_routes:
                tracks_for_grouping.append((next_id, track))
            next_id += 1

    if group_routes and tracks_for_grouping:
        eligible = _apply_route_groups(
            eligible, tracks_for_grouping, route_group_params
        )

    return ScreeningReport(
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        files_seen=files_seen,
        tracks_seen=tracks_seen,
        tracks_missing_timestamps=tracks_missing_timestamps,
        tracks_missing_elevation=tracks_missing_elevation,
        read_errors=dict(sorted(read_errors.items())),
        rejection_reasons=dict(sorted(rejection_reasons.items())),
        warning_counts=dict(sorted(warning_counts.items())),
        eligible=tuple(eligible),
        elapsed_seconds=time.perf_counter() - t0,
        route_grouped=group_routes,
    )


def _is_supported_track_path(path: Path) -> bool:
    name_lower = path.name.lower()
    return name_lower.endswith(".fit.gz") or path.suffix.lower() in SUPPORTED_SUFFIXES


def iter_track_files(directory: Path) -> Iterable[tuple[str, bytes]]:
    """Yield ``(file_name, bytes)`` for GPX/FIT/FIT.GZ files under ``directory``."""
    paths = sorted(
        p for p in directory.rglob("*") if p.is_file() and _is_supported_track_path(p)
    )
    for path in paths:
        raw = path.read_bytes()
        if path.name.lower().endswith(".fit.gz"):
            # Pass corrupt bytes through so alpha.read_file counts INVALID_FIT.
            with contextlib.suppress(OSError):
                raw = gzip.decompress(raw)
            yield path.name[:-3], raw
        else:
            yield path.name, raw
