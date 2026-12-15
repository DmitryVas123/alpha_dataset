"""Phase 3 duration method benchmark across published ALPHA methods.

Compares ``din33466``, ``naismith_langmuir``, ``tobler``, and ``swiss`` using
``alpha.library.compare_methods`` and aggregate relative-error distributions
(overall and stratified by distance, ascent, and average climb gradient).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import numpy as np

from alpha_dataset.alpha_api import alpha
from alpha_dataset.manifest import DatasetEntry
from alpha_dataset.screening import ScreenedTrack

ELEVATION_SPIKE_WARNING = "ELEVATION_SPIKE_DETECTED"
DEFAULT_BOOTSTRAP_RESAMPLES = 1000
DEFAULT_BOOTSTRAP_CONFIDENCE = 0.95
DEFAULT_BOOTSTRAP_SEED = 42

# Reference numbers from gpx_model/docs/adr/046-more-duration-methods.md (2026-12-12).
ADR046_REFERENCE_ROWS: tuple[tuple[str, int, str, str], ...] = (
    ("Owner's activities (ADR-046)", 5, "+46% / +7% / +1% / +64%", "3% / 4% / 3% / 5%"),
    (
        "Synthetic demo profile (ADR-046)",
        14,
        "+56% / -4% / -10% / +58%",
        "10% / 12% / 10% / 10%",
    ),
)


@dataclass(frozen=True)
class BootstrapCI:
    """Route-group cluster-bootstrap confidence interval for a scalar statistic."""

    low: float
    high: float
    n_resamples: int
    confidence: float = DEFAULT_BOOTSTRAP_CONFIDENCE


@dataclass(frozen=True)
class ErrorDistribution:
    """Aggregate distribution of signed relative errors ``method / recorded - 1``."""

    count: int
    p05: float
    p25: float
    median: float
    p75: float
    p95: float
    median_abs_error: float


@dataclass(frozen=True)
class MethodBenchmarkRow:
    """As-published and LOO-validated accuracy metrics for one duration method."""

    method: str
    label: str
    as_published: ErrorDistribution
    fitted_multiplier: float | None
    validated_folds: int | None
    validated_median_abs_error: float | None
    validated_max_abs_error: float | None
    published_median_ci: BootstrapCI | None = None
    published_medae_ci: BootstrapCI | None = None
    multiplier_ci: BootstrapCI | None = None


@dataclass(frozen=True)
class StratumRow:
    """Stratified as-published median signed and absolute error for one bucket."""

    dimension: str
    bucket: str
    count: int
    median_errors: dict[str, float]
    median_abs_errors: dict[str, float]


@dataclass(frozen=True)
class MethodBenchmarkReport:
    """Aggregate-only Phase 3 method comparison report."""

    dataset_id: str
    dataset_name: str
    licence: str
    attribution_text: str | None
    source_url: str | None
    generated_at_utc: str
    alpha_version: str
    algorithm_version: str
    subset_label: str
    n_activities: int
    n_groups: int
    route_grouped: bool
    fit_status: str
    min_groups: int
    lowest_methods: tuple[str, ...]
    methods: tuple[MethodBenchmarkRow, ...]
    stratified: tuple[StratumRow, ...]


def route_group_bootstrap_ci(
    grouped_values: Sequence[Sequence[float]],
    stat_fn: Callable[[np.ndarray[Any, np.dtype[np.float64]]], float],
    *,
    n_resamples: int = DEFAULT_BOOTSTRAP_RESAMPLES,
    confidence: float = DEFAULT_BOOTSTRAP_CONFIDENCE,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> BootstrapCI | None:
    """Compute a percentile cluster-bootstrap CI by resampling route groups.

    Resamples whole route groups with replacement so repeated walks of the same
    trail stay correlated rather than being treated as independent draws.
    Returns ``None`` when fewer than two distinct route groups are present.
    """
    non_empty = [
        np.asarray(vals, dtype=np.float64) for vals in grouped_values if len(vals) > 0
    ]
    n_groups = len(non_empty)
    if n_groups < 2 or n_resamples < 1:
        return None

    rng = np.random.default_rng(seed)
    stats = np.empty(n_resamples, dtype=np.float64)
    for i in range(n_resamples):
        chosen = rng.integers(0, n_groups, size=n_groups)
        sample = np.concatenate([non_empty[int(idx)] for idx in chosen])
        stats[i] = stat_fn(sample)

    alpha_tail = 0.5 * (1.0 - confidence)
    low, high = np.percentile(stats, [100.0 * alpha_tail, 100.0 * (1.0 - alpha_tail)])
    return BootstrapCI(
        low=float(low),
        high=float(high),
        n_resamples=n_resamples,
        confidence=confidence,
    )


def _error_distribution(errors: Sequence[float]) -> ErrorDistribution:
    arr = np.asarray(errors, dtype=np.float64)
    p05, p25, median, p75, p95 = np.percentile(arr, [5, 25, 50, 75, 95])
    return ErrorDistribution(
        count=int(arr.size),
        p05=float(p05),
        p25=float(p25),
        median=float(median),
        p75=float(p75),
        p95=float(p95),
        median_abs_error=float(np.median(np.abs(arr))),
    )


def _signed_error(track: ScreenedTrack, method: str) -> float:
    assert track.method_sample is not None
    ref_s = float(track.method_sample.reference_moving_s[method])
    return ref_s / track.moving_time_s - 1.0


def _avg_climb_gradient_pct(track: ScreenedTrack) -> float:
    if track.distance_m <= 0.0:
        return 0.0
    return 100.0 * track.ascent_m / track.distance_m


def _distance_bucket(track: ScreenedTrack) -> str:
    km = track.distance_m / 1000.0
    if km < 8.0:
        return "< 8 km"
    if km < 12.0:
        return "8 -- 12 km"
    return ">= 12 km"


def _ascent_bucket(track: ScreenedTrack) -> str:
    if track.ascent_m < 150.0:
        return "< 150 m"
    if track.ascent_m < 400.0:
        return "150 -- 400 m"
    return ">= 400 m"


def _gradient_bucket(track: ScreenedTrack) -> str:
    grad = _avg_climb_gradient_pct(track)
    if grad < 2.0:
        return "< 2%"
    if grad < 5.0:
        return "2 -- 5%"
    return ">= 5%"


_STRATA_SPECS: tuple[
    tuple[str, tuple[str, ...], Callable[[ScreenedTrack], str]], ...
] = (
    ("Distance", ("< 8 km", "8 -- 12 km", ">= 12 km"), _distance_bucket),
    ("Ascent", ("< 150 m", "150 -- 400 m", ">= 400 m"), _ascent_bucket),
    ("Average climb gradient", ("< 2%", "2 -- 5%", ">= 5%"), _gradient_bucket),
)


def exclude_warning(
    tracks: Sequence[ScreenedTrack], warning_code: str = ELEVATION_SPIKE_WARNING
) -> tuple[ScreenedTrack, ...]:
    """Return tracks that do not carry ``warning_code``."""
    return tuple(t for t in tracks if warning_code not in t.warning_codes)


def benchmark_methods(
    tracks: Sequence[ScreenedTrack],
    entry: DatasetEntry,
    *,
    subset_label: str = "all eligible",
    route_grouped: bool = False,
    baseline_params: alpha.BaselineParams | None = None,
    bootstrap_resamples: int = DEFAULT_BOOTSTRAP_RESAMPLES,
    bootstrap_seed: int = DEFAULT_BOOTSTRAP_SEED,
    generated_at_utc: str | None = None,
) -> MethodBenchmarkReport:
    """Compare all published ALPHA duration methods on ``tracks``."""
    timestamp = (
        generated_at_utc
        if generated_at_utc is not None
        else datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    usable = [t for t in tracks if t.method_sample is not None]
    method_samples = [t.method_sample for t in usable if t.method_sample is not None]
    comparison = alpha.compare_methods(method_samples, params=baseline_params)
    by_method = {m.method: m for m in comparison.methods}

    tracks_by_group: dict[int, list[ScreenedTrack]] = {}
    for t in usable:
        tracks_by_group.setdefault(t.sample.group, []).append(t)
    ordered_groups = [tracks_by_group[gid] for gid in sorted(tracks_by_group)]

    rows: list[MethodBenchmarkRow] = []
    for method in alpha.SCENARIO_METHODS:
        m_err = by_method.get(method)
        label = m_err.label if m_err is not None else method
        errors = [_signed_error(t, method) for t in usable]
        dist = (
            _error_distribution(errors)
            if errors
            else ErrorDistribution(
                count=0,
                p05=float("nan"),
                p25=float("nan"),
                median=float("nan"),
                p75=float("nan"),
                p95=float("nan"),
                median_abs_error=float("nan"),
            )
        )
        grouped_errors = [
            [_signed_error(t, method) for t in grp] for grp in ordered_groups
        ]
        grouped_ratios = [
            [1.0 + _signed_error(t, method) for t in grp] for grp in ordered_groups
        ]
        pub_med_ci = route_group_bootstrap_ci(
            grouped_errors,
            lambda a: float(np.median(a)),
            n_resamples=bootstrap_resamples,
            seed=bootstrap_seed,
        )
        pub_medae_ci = route_group_bootstrap_ci(
            grouped_errors,
            lambda a: float(np.median(np.abs(a))),
            n_resamples=bootstrap_resamples,
            seed=bootstrap_seed,
        )
        mult_ci = route_group_bootstrap_ci(
            grouped_ratios,
            lambda a: float(np.median(a)),
            n_resamples=bootstrap_resamples,
            seed=bootstrap_seed,
        )
        validation = m_err.validation if m_err is not None else None
        rows.append(
            MethodBenchmarkRow(
                method=method,
                label=label,
                as_published=dist,
                fitted_multiplier=(
                    float(m_err.multiplier)
                    if m_err is not None and m_err.multiplier is not None
                    else None
                ),
                validated_folds=validation.folds if validation is not None else None,
                validated_median_abs_error=(
                    float(validation.median_abs_error)
                    if validation is not None
                    else None
                ),
                validated_max_abs_error=(
                    float(validation.max_abs_error) if validation is not None else None
                ),
                published_median_ci=pub_med_ci,
                published_medae_ci=pub_medae_ci,
                multiplier_ci=mult_ci,
            )
        )

    stratified: list[StratumRow] = []
    for dim_name, bucket_order, bucket_fn in _STRATA_SPECS:
        grouped: dict[str, list[ScreenedTrack]] = {b: [] for b in bucket_order}
        for track in usable:
            grouped[bucket_fn(track)].append(track)
        for bucket in bucket_order:
            items = grouped[bucket]
            if not items:
                continue
            med_signed: dict[str, float] = {}
            med_abs: dict[str, float] = {}
            for method in alpha.SCENARIO_METHODS:
                errs = np.asarray(
                    [_signed_error(t, method) for t in items], dtype=np.float64
                )
                med_signed[method] = float(np.median(errs))
                med_abs[method] = float(np.median(np.abs(errs)))
            stratified.append(
                StratumRow(
                    dimension=dim_name,
                    bucket=bucket,
                    count=len(items),
                    median_errors=med_signed,
                    median_abs_errors=med_abs,
                )
            )

    return MethodBenchmarkReport(
        dataset_id=entry.dataset_id,
        dataset_name=entry.name,
        licence=entry.expected_licence,
        attribution_text=entry.attribution_text,
        source_url=entry.source_url,
        generated_at_utc=timestamp,
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        subset_label=subset_label,
        n_activities=comparison.n_activities,
        n_groups=comparison.n_groups,
        route_grouped=route_grouped,
        fit_status=str(comparison.status.value),
        min_groups=comparison.min_groups,
        lowest_methods=tuple(comparison.lowest),
        methods=tuple(rows),
        stratified=tuple(stratified),
    )


def _fmt_signed_pct(value: float) -> str:
    if np.isnan(value):
        return "n/a"
    return f"{value * 100.0:+.1f}%"


def _fmt_abs_pct(value: float | None) -> str:
    if value is None or np.isnan(value):
        return "n/a"
    return f"{value * 100.0:.1f}%"


def _fmt_mult(value: float | None) -> str:
    if value is None or np.isnan(value):
        return "n/a"
    return f"{value:.3f}x"


def format_benchmark_text(report: MethodBenchmarkReport) -> str:
    """Format a concise terminal summary of the Phase 3 method benchmark."""
    grouping_mode = "route-grouped" if report.route_grouped else "per-track (ungrouped)"
    lines = [
        f"Dataset:        {report.dataset_id} ({report.dataset_name})",
        f"Subset:         {report.subset_label}",
        f"ALPHA:          {report.alpha_version} "
        f"(algorithm {report.algorithm_version})",
        f"Samples/groups: {report.n_activities} activities, {report.n_groups} groups "
        f"({grouping_mode}, status={report.fit_status})",
        "",
        "Method              Published Med  IQR (P25..P75)      P05..P95            "
        "Mult    LOO MedAE  LOO MaxAE",
    ]
    for row in report.methods:
        d = row.as_published
        iqr = f"{_fmt_signed_pct(d.p25)}..{_fmt_signed_pct(d.p75)}"
        p5_95 = f"{_fmt_signed_pct(d.p05)}..{_fmt_signed_pct(d.p95)}"
        lines.append(
            f"{row.method:<19} {_fmt_signed_pct(d.median):>13}  {iqr:<19} "
            f"{p5_95:<19} {_fmt_mult(row.fitted_multiplier):>6}  "
            f"{_fmt_abs_pct(row.validated_median_abs_error):>9}  "
            f"{_fmt_abs_pct(row.validated_max_abs_error):>9}"
        )
    if report.lowest_methods:
        lines.append(f"\nLowest validated error: {', '.join(report.lowest_methods)}")
    return "\n".join(lines)


def _fmt_signed_ci(ci: BootstrapCI | None) -> str:
    if ci is None:
        return "n/a"
    return f"[{_fmt_signed_pct(ci.low)}, {_fmt_signed_pct(ci.high)}]"


def _markdown_method_table(report: MethodBenchmarkReport) -> list[str]:
    lines = [
        "| Method | As-published median (95% bootstrap CI) | IQR (P25 -- P75) "
        "| P05 -- P95 | As-published MedAE | Fitted multiplier "
        "| LOO MedAE | LOO MaxAE |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report.methods:
        d = row.as_published
        med_cell = (
            f"{_fmt_signed_pct(d.median)} {_fmt_signed_ci(row.published_median_ci)}"
            if row.published_median_ci is not None
            else _fmt_signed_pct(d.median)
        )
        lines.append(
            f"| `{row.method}` | {med_cell} "
            f"| {_fmt_signed_pct(d.p25)} -- {_fmt_signed_pct(d.p75)} "
            f"| {_fmt_signed_pct(d.p05)} -- {_fmt_signed_pct(d.p95)} "
            f"| {_fmt_abs_pct(d.median_abs_error)} "
            f"| {_fmt_mult(row.fitted_multiplier)} "
            f"| {_fmt_abs_pct(row.validated_median_abs_error)} "
            f"| {_fmt_abs_pct(row.validated_max_abs_error)} |"
        )
    return lines


def _markdown_stratified_tables(report: MethodBenchmarkReport) -> list[str]:
    lines: list[str] = []
    seen_dims: list[str] = []
    for s in report.stratified:
        if s.dimension not in seen_dims:
            seen_dims.append(s.dimension)

    for dim in seen_dims:
        lines.extend(
            [
                f"### By {dim.lower()}",
                "",
                "| Bucket | n | `din33466` | `naismith_langmuir` "
                "| `tobler` | `swiss` |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for s in report.stratified:
            if s.dimension != dim:
                continue
            cells = [
                f"{_fmt_signed_pct(s.median_errors[m])} "
                f"(MAE {_fmt_abs_pct(s.median_abs_errors[m])})"
                for m in alpha.SCENARIO_METHODS
            ]
            lines.append(f"| {s.bucket} | {s.count} | {' | '.join(cells)} |")
        lines.append("")
    return lines


def _adr046_summary_cell(report: MethodBenchmarkReport) -> tuple[str, str]:
    by_m = {r.method: r for r in report.methods}
    pub = " / ".join(
        _fmt_signed_pct(by_m[m].as_published.median) for m in alpha.SCENARIO_METHODS
    )
    val = " / ".join(
        _fmt_abs_pct(by_m[m].validated_median_abs_error) for m in alpha.SCENARIO_METHODS
    )
    return pub, val


def format_benchmark_markdown(
    report: MethodBenchmarkReport,
    *,
    clean_report: MethodBenchmarkReport | None = None,
) -> str:
    """Render an aggregate-only Markdown Phase 3 benchmark report."""
    grouping_note = (
        f"route-grouped ({report.n_groups} distinct route groups via "
        "`alpha.library.route_groups`)"
        if report.route_grouped
        else f"per-track ungrouped ({report.n_groups} groups; run `screen "
        "--group-routes` for repeat-route grouping)"
    )
    lines = [
        f"# Duration Method Benchmark --- `{report.dataset_id}`",
        "",
        "Aggregate-only comparison of ALPHA's four published duration methods "
        "(`din33466`, `naismith_langmuir`, `tobler`, `swiss`) via `alpha.library`.",
        "Contains no coordinates, track names, hike dates, or individual records.",
        "",
        "## Provenance and software",
        "",
        f"- **Dataset:** {report.dataset_name} (`{report.dataset_id}`)",
        f"- **Licence:** {report.licence}",
    ]
    if report.source_url:
        lines.append(f"- **Source:** {report.source_url}")
    if report.attribution_text:
        lines.append(f"- **Attribution:** {report.attribution_text}")
    lines.extend(
        [
            f"- **Benchmarked (UTC):** {report.generated_at_utc}",
            f"- **ALPHA version:** `{report.alpha_version}` "
            f"(algorithm `{report.algorithm_version}`)",
            f"- **Validation grouping:** {grouping_note}",
            "",
            f"## Overall results ({report.subset_label}, n = {report.n_activities}, "
            f"groups = {report.n_groups})",
            "",
            "Relative error is defined as `method / recorded - 1` (positive means the "
            "published method predicts longer than recorded moving time). LOO MedAE / "
            "MaxAE are leave-one-group-out validation errors after fitting a single "
            "speed multiplier via `alpha.library.compare_methods`.",
            "",
            *_markdown_method_table(report),
            "",
        ]
    )
    if report.lowest_methods:
        lowest = ", ".join(f"`{m}`" for m in report.lowest_methods)
        lines.append(
            f"**Lowest validated error (within 1 percentage point):** {lowest}"
        )
        lines.append("")

    if clean_report is not None and clean_report.n_activities != report.n_activities:
        excluded = report.n_activities - clean_report.n_activities
        lines.extend(
            [
                f"## Elevation-spike sensitivity ({clean_report.subset_label}, "
                f"n = {clean_report.n_activities}, groups = {clean_report.n_groups})",
                "",
                f"Excluding the {excluded} tracks flagged with "
                f"`{ELEVATION_SPIKE_WARNING}` separates watch elevation-spike "
                "artefacts from clean hiking tracks:",
                "",
                *_markdown_method_table(clean_report),
                "",
            ]
        )
        if clean_report.lowest_methods:
            lowest_clean = ", ".join(f"`{m}`" for m in clean_report.lowest_methods)
            lines.append(
                "**Lowest validated error on clean subset (within 1 percentage "
                f"point):** {lowest_clean}"
            )
            lines.append("")

    strat_target = (
        clean_report
        if clean_report is not None and clean_report.n_activities > 0
        else report
    )
    lines.extend(
        [
            f"## Stratified as-published errors ({strat_target.subset_label})",
            "",
            "Values show median signed relative error and median absolute error "
            "(MAE) per stratum.",
            "",
            *_markdown_stratified_tables(strat_target),
            "## Comparison with ALPHA ADR-046 baselines",
            "",
            "Order of methods: `din33466` / `naismith_langmuir` / `tobler` / `swiss`.",
            "",
            "| Dataset | Groups | As-published median | LOO validated MedAE |",
            "|---|---:|---|---|",
        ]
    )
    for label, groups, pub, val in ADR046_REFERENCE_ROWS:
        lines.append(f"| {label} | {groups} | {pub} | {val} |")

    pub_all, val_all = _adr046_summary_cell(report)
    lines.append(
        f"| `{report.dataset_id}` ({report.subset_label}) | {report.n_groups} "
        f"| {pub_all} | {val_all} |"
    )
    if clean_report is not None and clean_report.n_activities != report.n_activities:
        pub_clean, val_clean = _adr046_summary_cell(clean_report)
        lines.append(
            f"| `{clean_report.dataset_id}` ({clean_report.subset_label}) "
            f"| {clean_report.n_groups} | {pub_clean} | {val_clean} |"
        )
    lines.append("")
    return "\n".join(lines)
