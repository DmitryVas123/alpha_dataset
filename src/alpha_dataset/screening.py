"""Pure screening of GPX/FIT tracks through ``alpha.library``.

Tracks are read as raw bytes, analysed deterministically, and reduced to
coordinate-free metrics and rejection counts. Nothing is silently dropped:
every read error and ``sample_from_summary`` rejection reason is counted.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from alpha_dataset.alpha_api import alpha

SUPPORTED_SUFFIXES = (".gpx", ".fit")


@dataclass(frozen=True)
class ScreenedTrack:
    """Coordinate-free summary of one eligible recorded track."""

    track_index: int
    distance_m: float
    ascent_m: float
    descent_m: float
    moving_time_s: float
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
    read_errors: dict[str, int]
    rejection_reasons: dict[str, int]
    warning_counts: dict[str, int]
    eligible: tuple[ScreenedTrack, ...]


def screen_bytes(
    items: Iterable[tuple[str, bytes]],
    *,
    analysis_params: alpha.AnalysisParams | None = None,
    baseline_params: alpha.BaselineParams | None = None,
) -> ScreeningReport:
    """Screen ``(file_name, raw_bytes)`` pairs using ``alpha.library``.

    Each track gets a sequential integer id and its own group by default;
    caller-side route grouping can regroup eligible tracks afterwards.
    """
    read_errors: Counter[str] = Counter()
    rejection_reasons: Counter[str] = Counter()
    warning_counts: Counter[str] = Counter()
    eligible: list[ScreenedTrack] = []

    files_seen = 0
    tracks_seen = 0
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
            analysis = alpha.analyse(source_track.track, params=analysis_params)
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
                    distance_m=summary.distance_m,
                    ascent_m=summary.ascent_m,
                    descent_m=summary.descent_m,
                    moving_time_s=summary.moving_time_s,
                    warning_codes=codes,
                    sample=sample_or_reason,
                    method_sample=method_sample,
                )
            )
            next_id += 1

    return ScreeningReport(
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        files_seen=files_seen,
        tracks_seen=tracks_seen,
        read_errors=dict(sorted(read_errors.items())),
        rejection_reasons=dict(sorted(rejection_reasons.items())),
        warning_counts=dict(sorted(warning_counts.items())),
        eligible=tuple(eligible),
    )


def iter_track_files(directory: Path) -> Iterable[tuple[str, bytes]]:
    """Yield ``(file_name, bytes)`` for GPX/FIT files under ``directory``."""
    paths = sorted(
        p
        for p in directory.rglob("*")
        if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES
    )
    for path in paths:
        yield path.name, path.read_bytes()
