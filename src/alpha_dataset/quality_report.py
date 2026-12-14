"""Aggregate-only data-quality report for screened public datasets.

Contains only aggregate counts, rejection reasons, warning frequencies, and
percentiles --- never coordinates, track names, hike dates, or file paths.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np

from alpha_dataset.manifest import DatasetEntry
from alpha_dataset.screening import ScreeningReport


@dataclass(frozen=True)
class MetricDistribution:
    """Aggregate distribution percentiles for one scalar metric."""

    count: int
    min_value: float
    p05: float
    p25: float
    median: float
    p75: float
    p95: float
    max_value: float


@dataclass(frozen=True)
class DataQualitySummary:
    """Aggregate screening and data-quality summary for one dataset."""

    dataset_id: str
    dataset_name: str
    licence: str
    attribution_text: str | None
    source_url: str | None
    generated_at_utc: str
    alpha_version: str
    algorithm_version: str
    files_seen: int
    tracks_seen: int
    tracks_missing_timestamps: int
    tracks_missing_elevation: int
    eligible_count: int
    elapsed_seconds: float
    read_errors: dict[str, int]
    rejection_reasons: dict[str, int]
    warning_counts: dict[str, int]
    distance_m: MetricDistribution | None
    ascent_m: MetricDistribution | None
    descent_m: MetricDistribution | None
    moving_time_s: MetricDistribution | None


def _distribution(values: Sequence[float]) -> MetricDistribution | None:
    if not values:
        return None
    arr = np.asarray(values, dtype=np.float64)
    p05, p25, median, p75, p95 = np.percentile(arr, [5, 25, 50, 75, 95])
    return MetricDistribution(
        count=int(arr.size),
        min_value=float(np.min(arr)),
        p05=float(p05),
        p25=float(p25),
        median=float(median),
        p75=float(p75),
        p95=float(p95),
        max_value=float(np.max(arr)),
    )


def summarize_quality(
    report: ScreeningReport,
    entry: DatasetEntry,
    *,
    generated_at_utc: str | None = None,
) -> DataQualitySummary:
    """Build an aggregate ``DataQualitySummary`` from a ``ScreeningReport``."""
    timestamp = (
        generated_at_utc
        if generated_at_utc is not None
        else datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    return DataQualitySummary(
        dataset_id=entry.dataset_id,
        dataset_name=entry.name,
        licence=entry.expected_licence,
        attribution_text=entry.attribution_text,
        source_url=entry.source_url,
        generated_at_utc=timestamp,
        alpha_version=report.alpha_version,
        algorithm_version=report.algorithm_version,
        files_seen=report.files_seen,
        tracks_seen=report.tracks_seen,
        tracks_missing_timestamps=report.tracks_missing_timestamps,
        tracks_missing_elevation=report.tracks_missing_elevation,
        eligible_count=len(report.eligible),
        elapsed_seconds=report.elapsed_seconds,
        read_errors=dict(report.read_errors),
        rejection_reasons=dict(report.rejection_reasons),
        warning_counts=dict(report.warning_counts),
        distance_m=_distribution([t.distance_m for t in report.eligible]),
        ascent_m=_distribution([t.ascent_m for t in report.eligible]),
        descent_m=_distribution([t.descent_m for t in report.eligible]),
        moving_time_s=_distribution([t.moving_time_s for t in report.eligible]),
    )


def _pct(part: int, whole: int) -> str:
    if whole <= 0:
        return "n/a"
    return f"{100.0 * part / whole:.1f}%"


def format_quality_text(summary: DataQualitySummary) -> str:
    """Format a concise terminal summary of screening results."""
    lines = [
        f"Dataset:                    {summary.dataset_id} ({summary.dataset_name})",
        f"ALPHA:                      {summary.alpha_version} "
        f"(algorithm {summary.algorithm_version})",
        f"Files seen:                 {summary.files_seen}",
        f"Read errors:                {sum(summary.read_errors.values())}",
        f"Tracks seen:                {summary.tracks_seen}",
        f"Tracks missing timestamps:  {summary.tracks_missing_timestamps}",
        f"Tracks missing elevation:   {summary.tracks_missing_elevation}",
        f"Eligible samples:           {summary.eligible_count} "
        f"({_pct(summary.eligible_count, summary.tracks_seen)} of tracks)",
        f"Screening runtime:          {summary.elapsed_seconds:.2f} s",
    ]
    if summary.read_errors:
        lines.append("Read errors by code:")
        for code, count in summary.read_errors.items():
            lines.append(f"  {code}: {count}")
    if summary.rejection_reasons:
        lines.append("Rejection reasons:")
        for reason, count in summary.rejection_reasons.items():
            lines.append(f"  {reason}: {count}")
    if summary.warning_counts:
        lines.append("Quality warnings:")
        for code, count in summary.warning_counts.items():
            lines.append(f"  {code}: {count} ({_pct(count, summary.tracks_seen)})")
    return "\n".join(lines)


def _dist_row(label: str, dist: MetricDistribution | None, scale: float = 1.0) -> str:
    if dist is None:
        return f"| {label} | n/a | n/a | n/a | n/a | n/a |"
    return (
        f"| {label} "
        f"| {dist.min_value / scale:.2f} "
        f"| {dist.p05 / scale:.2f} "
        f"| {dist.p25 / scale:.2f} -- {dist.p75 / scale:.2f} "
        f"| {dist.median / scale:.2f} "
        f"| {dist.p95 / scale:.2f} -- {dist.max_value / scale:.2f} |"
    )


def format_quality_markdown(summary: DataQualitySummary) -> str:
    """Render an aggregate-only Markdown data-quality report for ``reports/``."""
    lines = [
        f"# Data-Quality Screening Report --- `{summary.dataset_id}`",
        "",
        "Aggregate-only screening summary produced via `alpha.library`.",
        "Contains no coordinates, track names, hike dates, or individual records.",
        "",
        "## Provenance and software",
        "",
        f"- **Dataset:** {summary.dataset_name} (`{summary.dataset_id}`)",
        f"- **Licence:** {summary.licence}",
    ]
    if summary.source_url:
        lines.append(f"- **Source:** {summary.source_url}")
    if summary.attribution_text:
        lines.append(f"- **Attribution:** {summary.attribution_text}")
    lines.extend(
        [
            f"- **Screened (UTC):** {summary.generated_at_utc}",
            f"- **ALPHA version:** `{summary.alpha_version}` "
            f"(algorithm `{summary.algorithm_version}`)",
            "",
            "## Screening counts",
            "",
            "| Metric | Count | Share |",
            "|---|---:|---:|",
            f"| Files seen | {summary.files_seen} | 100.0% |",
            f"| File read errors | {sum(summary.read_errors.values())} "
            f"| {_pct(sum(summary.read_errors.values()), summary.files_seen)} |",
            f"| Tracks seen | {summary.tracks_seen} | --- |",
            f"| Tracks missing timestamps | {summary.tracks_missing_timestamps} "
            f"| {_pct(summary.tracks_missing_timestamps, summary.tracks_seen)} |",
            f"| Tracks missing elevation | {summary.tracks_missing_elevation} "
            f"| {_pct(summary.tracks_missing_elevation, summary.tracks_seen)} |",
            f"| Eligible samples | {summary.eligible_count} "
            f"| {_pct(summary.eligible_count, summary.tracks_seen)} |",
            "",
            "## Read errors by `ReadErrorCode`",
            "",
        ]
    )
    if summary.read_errors:
        lines.extend(["| Code | Count |", "|---|---:|"])
        for code, count in summary.read_errors.items():
            lines.append(f"| `{code}` | {count} |")
    else:
        lines.append("_None._")

    lines.extend(["", "## `sample_from_summary` rejections", ""])
    if summary.rejection_reasons:
        lines.extend(["| Reason | Count |", "|---|---:|"])
        for reason, count in summary.rejection_reasons.items():
            lines.append(f"| {reason} | {count} |")
    else:
        lines.append("_None._")

    lines.extend(["", "## Quality warning frequencies", ""])
    if summary.warning_counts:
        lines.extend(["| Warning code | Count | % of tracks |", "|---|---:|---:|"])
        for code, count in summary.warning_counts.items():
            lines.append(
                f"| `{code}` | {count} | {_pct(count, summary.tracks_seen)} |"
            )
    else:
        lines.append("_None._")

    lines.extend(
        [
            "",
            "## Eligible sample distributions (aggregate)",
            "",
            "| Metric | Min | P05 | IQR (P25 -- P75) | Median | P95 -- Max |",
            "|---|---:|---:|---:|---:|---:|",
            _dist_row("Distance (km)", summary.distance_m, scale=1000.0),
            _dist_row("Ascent (m)", summary.ascent_m, scale=1.0),
            _dist_row("Descent (m)", summary.descent_m, scale=1.0),
            _dist_row("Moving time (min)", summary.moving_time_s, scale=60.0),
            "",
        ]
    )
    return "\n".join(lines)
