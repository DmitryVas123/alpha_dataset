"""Local-only JSON summary cache for screened datasets (no database).

Caches live in ``data/cache/<dataset_id>.json`` (git-ignored) and store only
coordinate-free, path-free, name-free, date-free SI metrics and aggregate
screening counts so downstream benchmark phases do not need to re-parse raw
GPX/FIT files.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from alpha_dataset.alpha_api import alpha
from alpha_dataset.screening import ScreenedTrack, ScreeningReport

CACHE_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class CachedScreening:
    """Loaded local cache record for one screened dataset."""

    dataset_id: str
    screened_at_utc: str
    report: ScreeningReport


def _track_to_dict(track: ScreenedTrack) -> dict[str, Any]:
    ref_times: dict[str, float] | None = None
    if track.method_sample is not None:
        ref_times = {
            str(k): float(v)
            for k, v in track.method_sample.reference_moving_s.items()
        }
    return {
        "track_index": track.track_index,
        "group": track.sample.group,
        "point_count": track.point_count,
        "distance_m": track.distance_m,
        "ascent_m": track.ascent_m,
        "descent_m": track.descent_m,
        "moving_time_s": track.moving_time_s,
        "elapsed_time_s": track.elapsed_time_s,
        "stopped_time_s": track.stopped_time_s,
        "warning_codes": list(track.warning_codes),
        "reference_moving_s": ref_times,
    }


def _track_from_dict(item: dict[str, Any]) -> ScreenedTrack:
    track_index = int(item["track_index"])
    group = int(item.get("group", track_index))
    distance_m = float(item["distance_m"])
    ascent_m = float(item["ascent_m"])
    descent_m = float(item["descent_m"])
    moving_time_s = float(item["moving_time_s"])
    sample = alpha.ActivitySample(
        track_id=track_index,
        group=group,
        name=None,
        started_at_utc=None,
        distance_m=distance_m,
        ascent_m=ascent_m,
        descent_m=descent_m,
        moving_time_s=moving_time_s,
    )
    raw_refs = item.get("reference_moving_s")
    method_sample: alpha.MethodSample | None = None
    if raw_refs is not None:
        method_sample = alpha.MethodSample(
            sample,
            {str(k): float(v) for k, v in raw_refs.items()},
        )
    elapsed_raw = item.get("elapsed_time_s")
    stopped_raw = item.get("stopped_time_s")
    return ScreenedTrack(
        track_index=track_index,
        point_count=int(item["point_count"]),
        distance_m=distance_m,
        ascent_m=ascent_m,
        descent_m=descent_m,
        moving_time_s=moving_time_s,
        elapsed_time_s=None if elapsed_raw is None else float(elapsed_raw),
        stopped_time_s=None if stopped_raw is None else float(stopped_raw),
        warning_codes=tuple(str(c) for c in item["warning_codes"]),
        sample=sample,
        method_sample=method_sample,
    )


def cache_path_for(dataset_id: str, cache_dir: Path) -> Path:
    """Return the JSON cache path for ``dataset_id`` under ``cache_dir``."""
    return cache_dir / f"{dataset_id}.json"


def save_screening_cache(
    report: ScreeningReport,
    dataset_id: str,
    cache_dir: Path,
    *,
    screened_at_utc: str | None = None,
) -> Path:
    """Persist a coordinate-free ``ScreeningReport`` to ``data/cache/<id>.json``."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    timestamp = (
        screened_at_utc
        if screened_at_utc is not None
        else datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    payload: dict[str, Any] = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "dataset_id": dataset_id,
        "screened_at_utc": timestamp,
        "alpha_version": report.alpha_version,
        "algorithm_version": report.algorithm_version,
        "files_seen": report.files_seen,
        "tracks_seen": report.tracks_seen,
        "tracks_missing_timestamps": report.tracks_missing_timestamps,
        "tracks_missing_elevation": report.tracks_missing_elevation,
        "read_errors": report.read_errors,
        "rejection_reasons": report.rejection_reasons,
        "warning_counts": report.warning_counts,
        "elapsed_seconds": round(report.elapsed_seconds, 4),
        "route_grouped": report.route_grouped,
        "eligible_count": len(report.eligible),
        "eligible": [_track_to_dict(t) for t in report.eligible],
    }
    target = cache_path_for(dataset_id, cache_dir)
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return target


def load_screening_cache(dataset_id: str, cache_dir: Path) -> CachedScreening:
    """Load a previously saved ``ScreeningReport`` from ``data/cache/<id>.json``."""
    target = cache_path_for(dataset_id, cache_dir)
    payload = json.loads(target.read_text(encoding="utf-8"))
    version = payload.get("schema_version")
    if version != CACHE_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported cache schema_version={version!r} in {target} "
            f"(expected {CACHE_SCHEMA_VERSION})."
        )
    report = ScreeningReport(
        alpha_version=str(payload["alpha_version"]),
        algorithm_version=str(payload["algorithm_version"]),
        files_seen=int(payload["files_seen"]),
        tracks_seen=int(payload["tracks_seen"]),
        tracks_missing_timestamps=int(payload["tracks_missing_timestamps"]),
        tracks_missing_elevation=int(payload["tracks_missing_elevation"]),
        read_errors={str(k): int(v) for k, v in payload["read_errors"].items()},
        rejection_reasons={
            str(k): int(v) for k, v in payload["rejection_reasons"].items()
        },
        warning_counts={str(k): int(v) for k, v in payload["warning_counts"].items()},
        eligible=tuple(_track_from_dict(item) for item in payload["eligible"]),
        elapsed_seconds=float(payload.get("elapsed_seconds", 0.0)),
        route_grouped=bool(payload.get("route_grouped", False)),
    )
    return CachedScreening(
        dataset_id=str(payload["dataset_id"]),
        screened_at_utc=str(payload["screened_at_utc"]),
        report=report,
    )
