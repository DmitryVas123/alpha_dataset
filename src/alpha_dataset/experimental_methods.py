"""Experimental duration methods evaluated alongside ALPHA's published methods.

Strictly lives in ``alpha_dataset`` (experiment-first, outside ``gpx_model``)
and calls only ``alpha.library`` (ADR-045). Evaluates candidate rules on the
exact same ``alpha.library.method_inputs(analysis)`` 50 m profile steps and
uses the exact same route-grouped LOO single-multiplier validation as
``alpha.library.compare_methods``.

Experimental methods implemented:
- ``munter``: Werner Munter's time calculation (rate 4 uphill/flat, rate 6
  downhill on trails).
- ``campbell_2019_10``: Campbell, Dennison, Butler & Page (2019), *Applied
  Geography* 106, Table 2, 10th percentile (hiking pace, 4.75 km/h on flat).
- ``campbell_2019_50``: Campbell et al. (2019), Table 2, 50th percentile
  (Strava overall foot-travel median, 9.19 km/h on flat).
"""

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np

from alpha_dataset.alpha_api import alpha
from alpha_dataset.benchmarks import (
    DEFAULT_BOOTSTRAP_RESAMPLES,
    DEFAULT_BOOTSTRAP_SEED,
    ELEVATION_SPIKE_WARNING,
    BootstrapCI,
    ErrorDistribution,
    route_group_bootstrap_ci,
)
from alpha_dataset.manifest import DatasetEntry

EXPERIMENTAL_METHOD_LABELS: dict[str, str] = {
    "munter": "Munter's rule (up 4 / down 6)",
    "campbell_2019_10": "Campbell 2019 (10th pct, hiking)",
    "campbell_2019_50": "Campbell 2019 (50th pct, median)",
}
EXPERIMENTAL_METHODS: tuple[str, ...] = tuple(EXPERIMENTAL_METHOD_LABELS)

# Campbell et al. (2019, Applied Geography 106:93-107, Table 2) Lorentzian
# parameters (a, b, c, d, e) for travel rate in m/s vs slope angle in degrees,
# parametrized over [-30, +30] degrees.
_CAMPBELL_2019_PARAMS: dict[str, tuple[float, float, float, float, float]] = {
    "campbell_2019_10": (-1.568, 13.328, 38.892, 0.404, -0.00323),
    "campbell_2019_50": (-2.171, 10.064, 63.660, 0.628, -0.00463),
}
_CAMPBELL_MAX_SLOPE_DEG = 30.0


@dataclass(frozen=True)
class ExperimentalTrackSample:
    """Coordinate-free track sample carrying built-in + experimental ref times."""

    track_index: int
    group: int
    moving_time_s: float
    warning_codes: tuple[str, ...]
    reference_moving_s: dict[str, float]
    distance_m: float = 0.0
    ascent_m: float = 0.0
    tobler_rejected: bool = False
    max_bin_slope_pct: float = 0.0


@dataclass(frozen=True)
class ExperimentalMethodRow:
    """Aggregate accuracy row for one built-in or experimental method."""

    method: str
    label: str
    is_experimental: bool
    as_published: ErrorDistribution
    published_median_ci: BootstrapCI | None
    fitted_multiplier: float | None
    validated_folds: int | None
    validated_median_abs_error: float | None
    validated_max_abs_error: float | None
    n_used: int = 0


@dataclass(frozen=True)
class ExperimentalGradientStratum:
    """Gradient-stratified as-published accuracy across all methods."""

    bucket: str
    count: int
    median_errors: dict[str, float]
    median_abs_errors: dict[str, float]


@dataclass(frozen=True)
class ToblerRejectedSummary:
    """Aggregate behaviour of non-failing methods on Tobler-rejected tracks."""

    elevation_source: str
    rejected_count: int
    total_count: int
    spike_flagged_count: int
    max_bin_slope_median_pct: float
    max_bin_slope_max_pct: float
    rows: tuple[ExperimentalMethodRow, ...]


@dataclass(frozen=True)
class ExperimentalComparisonReport:
    """Aggregate-only comparison of built-in + experimental duration methods."""

    dataset_id: str
    dataset_name: str
    licence: str
    attribution_text: str | None
    source_url: str | None
    generated_at_utc: str
    alpha_version: str
    algorithm_version: str
    elevation_source: str
    subset_label: str
    n_activities: int
    n_groups: int
    route_grouped: bool
    lowest_methods: tuple[str, ...]
    rows: tuple[ExperimentalMethodRow, ...]
    gradient_strata: tuple[ExperimentalGradientStratum, ...] = ()
    tobler_rejected: ToblerRejectedSummary | None = None
    # Tracks every method could estimate: the ranking uses only these, so a
    # method that skips hard tracks (Tobler's >100% guard) is not favoured.
    ranked_count: int = 0


def munter_moving_s(inputs: alpha.ScenarioInputs) -> float:
    """Compute Munter's rule moving time (s) from 50 m profile steps.

    For each step ``(dx_m, dh_m)``:
    - uphill / flat (``dh_m >= 0``): ``(dx_km + dh_m / 100) / 4`` hours
    - downhill (``dh_m < 0``): ``(dx_km + |dh_m| / 100) / 6`` hours
    """
    if not inputs.steps:
        raise ValueError("Munter's step rule requires profile steps.")
    total_h = 0.0
    for dx_m, dh_m in inputs.steps:
        if dx_m <= 0.0 and dh_m == 0.0:
            continue
        units = dx_m / 1000.0 + abs(dh_m) / 100.0
        rate = 4.0 if dh_m >= 0.0 else 6.0
        total_h += units / rate
    return total_h * 3600.0


def campbell_speed_m_s(slope_deg: float, percentile_key: str) -> float:
    """Campbell et al. (2019) modified Lorentzian speed (m/s) for slope (deg)."""
    a, b, c, d, e = _CAMPBELL_2019_PARAMS[percentile_key]
    clamped = max(-_CAMPBELL_MAX_SLOPE_DEG, min(_CAMPBELL_MAX_SLOPE_DEG, slope_deg))
    lorentz = c / (math.pi * b * (1.0 + ((clamped - a) / b) ** 2))
    return max(0.05, lorentz + d + e * clamped)


def campbell_moving_s(inputs: alpha.ScenarioInputs, percentile_key: str) -> float:
    """Compute Campbell (2019) moving time (s) along 50 m profile steps."""
    if not inputs.steps:
        raise ValueError("Campbell (2019) requires profile steps.")
    total_s = 0.0
    for dx_m, dh_m in inputs.steps:
        if dx_m <= 0.0:
            continue
        slope_deg = math.degrees(math.atan2(dh_m, dx_m))
        speed = campbell_speed_m_s(slope_deg, percentile_key)
        total_s += dx_m / speed
    return total_s


def experimental_reference_times(inputs: alpha.ScenarioInputs) -> dict[str, float]:
    """Compute reference moving times (s) for all experimental methods."""
    return {
        "munter": munter_moving_s(inputs),
        "campbell_2019_10": campbell_moving_s(inputs, "campbell_2019_10"),
        "campbell_2019_50": campbell_moving_s(inputs, "campbell_2019_50"),
    }


def _route_grouped_loo_fit(
    samples: Sequence[ExperimentalTrackSample],
    method: str,
    *,
    min_groups: int = 5,
) -> tuple[float | None, int | None, float | None, float | None]:
    """Replicate ALPHA's route-grouped geometric-mean multiplier + LOO validation."""
    by_group: dict[int, list[tuple[float, float]]] = {}
    for s in samples:
        if method not in s.reference_moving_s:
            continue
        by_group.setdefault(s.group, []).append(
            (s.reference_moving_s[method], s.moving_time_s)
        )
    if len(by_group) < min_groups:
        return None, None, None, None

    group_mean_logs: dict[int, float] = {
        gid: float(np.mean([math.log(ref / rec) for ref, rec in pairs]))
        for gid, pairs in by_group.items()
    }
    multiplier = math.exp(float(np.mean(list(group_mean_logs.values()))))

    loo_abs_errors: list[float] = []
    for held_gid, held_pairs in by_group.items():
        train_logs = [val for gid, val in group_mean_logs.items() if gid != held_gid]
        fold_mult = math.exp(float(np.mean(train_logs)))
        for ref, rec in held_pairs:
            pred = ref / fold_mult
            loo_abs_errors.append(abs(pred / rec - 1.0))

    arr = np.asarray(loo_abs_errors, dtype=np.float64)
    return multiplier, len(by_group), float(np.median(arr)), float(np.max(arr))


def _builtin_reference_times_resilient(
    analysis: alpha.Analysis,
    inputs: alpha.ScenarioInputs,
    reference_din: alpha.DinAssumptions,
) -> tuple[dict[str, float], bool]:
    """Compute built-in method times; fall back per method if Tobler refuses bins."""
    try:
        return dict(alpha.method_reference_times(inputs, reference_din)), False
    except Exception:
        pass

    refs: dict[str, float] = {}
    tobler_rejected = False
    for method in alpha.SCENARIO_METHODS:
        try:
            res = alpha.run_scenarios(
                analysis, reference_din, speed_multipliers=(1.0,), method=method
            )
            refs[method] = float(res.scenarios[0].breakdown.moving_s)
        except Exception:
            if method == "tobler":
                tobler_rejected = True
    return refs, tobler_rejected


def collect_experimental_samples(
    items: Iterable[tuple[str, bytes]],
    *,
    group_routes: bool = False,
    group_by_index: dict[int, int] | None = None,
    elevation_replacer: Callable[[alpha.Track], alpha.Track] | None = None,
) -> tuple[ExperimentalTrackSample, ...]:
    """Read tracks via ``alpha.library`` and compute built-in + experimental times."""
    reference_din = alpha.din_assumptions()
    samples: list[ExperimentalTrackSample] = []
    tracks_for_grouping: list[tuple[int, alpha.Track]] = []
    next_id = 1

    for file_name, raw in items:
        try:
            doc = alpha.read_file(raw, file_name)
        except alpha.GpxReadError:
            continue
        for source_track in doc.tracks:
            track = source_track.track
            if elevation_replacer is not None:
                track = elevation_replacer(track)
            analysis = alpha.analyse(track)
            sample_or_reason = alpha.sample_from_summary(
                analysis.summary, track_id=next_id, group=next_id
            )
            if isinstance(sample_or_reason, str):
                continue
            try:
                inputs = alpha.method_inputs(analysis)
                builtin_refs, tobler_rejected = _builtin_reference_times_resilient(
                    analysis, inputs, reference_din
                )
                exp_refs = experimental_reference_times(inputs)
            except Exception:
                continue

            max_bin_slope = max(
                (abs(dh) / dx * 100.0 for dx, dh in inputs.steps if dx > 0.0),
                default=0.0,
            )
            assigned_group = (
                group_by_index.get(next_id, next_id)
                if group_by_index is not None
                else next_id
            )
            samples.append(
                ExperimentalTrackSample(
                    track_index=next_id,
                    group=assigned_group,
                    moving_time_s=sample_or_reason.moving_time_s,
                    warning_codes=tuple(str(w.code) for w in analysis.warnings),
                    reference_moving_s={**builtin_refs, **exp_refs},
                    distance_m=sample_or_reason.distance_m,
                    ascent_m=sample_or_reason.ascent_m,
                    tobler_rejected=tobler_rejected,
                    max_bin_slope_pct=max_bin_slope,
                )
            )
            if group_routes and group_by_index is None:
                tracks_for_grouping.append((next_id, track))
            next_id += 1

    if group_routes and group_by_index is None and tracks_for_grouping:
        groups = alpha.route_groups(tracks_for_grouping)
        gid_map: dict[int, int] = {}
        for gid, rg in enumerate(groups, start=1):
            for member in rg.members:
                gid_map[member.track_id] = gid
        samples = [
            ExperimentalTrackSample(
                track_index=s.track_index,
                group=gid_map.get(s.track_index, s.track_index),
                moving_time_s=s.moving_time_s,
                warning_codes=s.warning_codes,
                reference_moving_s=s.reference_moving_s,
                distance_m=s.distance_m,
                ascent_m=s.ascent_m,
                tobler_rejected=s.tobler_rejected,
                max_bin_slope_pct=s.max_bin_slope_pct,
            )
            for s in samples
        ]

    return tuple(samples)


def _gradient_bucket(sample: ExperimentalTrackSample) -> str:
    grad = 100.0 * sample.ascent_m / sample.distance_m if sample.distance_m > 0 else 0.0
    if grad < 2.0:
        return "< 2%"
    if grad < 5.0:
        return "2 -- 5%"
    return ">= 5%"


def _build_method_rows(
    samples: Sequence[ExperimentalTrackSample],
    method_names: Sequence[str],
    *,
    min_groups: int,
    bootstrap_resamples: int,
    bootstrap_seed: int,
) -> list[ExperimentalMethodRow]:
    by_group: dict[int, list[ExperimentalTrackSample]] = {}
    for s in samples:
        by_group.setdefault(s.group, []).append(s)
    ordered_groups = [by_group[gid] for gid in sorted(by_group)]

    rows: list[ExperimentalMethodRow] = []
    for method in method_names:
        usable = [s for s in samples if method in s.reference_moving_s]
        errors = [s.reference_moving_s[method] / s.moving_time_s - 1.0 for s in usable]
        if errors:
            arr = np.asarray(errors, dtype=np.float64)
            p05, p25, med, p75, p95 = np.percentile(arr, [5, 25, 50, 75, 95])
            dist = ErrorDistribution(
                count=int(arr.size),
                p05=float(p05),
                p25=float(p25),
                median=float(med),
                p75=float(p75),
                p95=float(p95),
                median_abs_error=float(np.median(np.abs(arr))),
            )
        else:
            dist = ErrorDistribution(
                count=0,
                p05=float("nan"),
                p25=float("nan"),
                median=float("nan"),
                p75=float("nan"),
                p95=float("nan"),
                median_abs_error=float("nan"),
            )

        grouped_errors = [
            [
                s.reference_moving_s[method] / s.moving_time_s - 1.0
                for s in grp
                if method in s.reference_moving_s
            ]
            for grp in ordered_groups
        ]
        med_ci = route_group_bootstrap_ci(
            grouped_errors,
            lambda a: float(np.median(a)),
            n_resamples=bootstrap_resamples,
            seed=bootstrap_seed,
        )
        mult, folds, loo_medae, loo_maxae = _route_grouped_loo_fit(
            usable, method, min_groups=min_groups
        )
        is_exp = method in EXPERIMENTAL_METHOD_LABELS
        label = EXPERIMENTAL_METHOD_LABELS.get(method, method)
        rows.append(
            ExperimentalMethodRow(
                method=method,
                label=label,
                is_experimental=is_exp,
                as_published=dist,
                published_median_ci=med_ci,
                fitted_multiplier=mult,
                validated_folds=folds,
                validated_median_abs_error=loo_medae,
                validated_max_abs_error=loo_maxae,
                n_used=len(usable),
            )
        )
    return rows


def summarize_tobler_rejected(
    samples: Sequence[ExperimentalTrackSample],
    *,
    elevation_source: str,
    min_groups: int = 5,
    bootstrap_resamples: int = DEFAULT_BOOTSTRAP_RESAMPLES,
    bootstrap_seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> ToblerRejectedSummary | None:
    """Summarize non-failing methods on tracks where Tobler rejected >100% bins."""
    rejected = [s for s in samples if s.tobler_rejected]
    if not rejected:
        return None
    non_tobler = [
        m for m in (*alpha.SCENARIO_METHODS, *EXPERIMENTAL_METHODS) if m != "tobler"
    ]
    rows = _build_method_rows(
        rejected,
        non_tobler,
        min_groups=min_groups,
        bootstrap_resamples=bootstrap_resamples,
        bootstrap_seed=bootstrap_seed,
    )
    slopes = np.asarray([s.max_bin_slope_pct for s in rejected], dtype=np.float64)
    spike_count = sum(1 for s in rejected if ELEVATION_SPIKE_WARNING in s.warning_codes)
    return ToblerRejectedSummary(
        elevation_source=elevation_source,
        rejected_count=len(rejected),
        total_count=len(samples),
        spike_flagged_count=spike_count,
        max_bin_slope_median_pct=float(np.median(slopes)),
        max_bin_slope_max_pct=float(np.max(slopes)),
        rows=tuple(rows),
    )


def compare_experimental_methods(
    samples: Sequence[ExperimentalTrackSample],
    entry: DatasetEntry,
    *,
    elevation_source: str = "recorded",
    subset_label: str = "all eligible",
    route_grouped: bool = False,
    min_groups: int = 5,
    tie_error: float = 0.01,
    bootstrap_resamples: int = DEFAULT_BOOTSTRAP_RESAMPLES,
    bootstrap_seed: int = DEFAULT_BOOTSTRAP_SEED,
    generated_at_utc: str | None = None,
) -> ExperimentalComparisonReport:
    """Compare ALPHA's 4 built-in methods against Munter and Campbell (2019)."""
    timestamp = (
        generated_at_utc
        if generated_at_utc is not None
        else datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    all_method_names = (*alpha.SCENARIO_METHODS, *EXPERIMENTAL_METHODS)
    by_group: dict[int, list[ExperimentalTrackSample]] = {}
    for s in samples:
        by_group.setdefault(s.group, []).append(s)

    rows = _build_method_rows(
        samples,
        all_method_names,
        min_groups=min_groups,
        bootstrap_resamples=bootstrap_resamples,
        bootstrap_seed=bootstrap_seed,
    )

    buckets: tuple[str, ...] = ("< 2%", "2 -- 5%", ">= 5%")
    by_bucket: dict[str, list[ExperimentalTrackSample]] = {b: [] for b in buckets}
    for s in samples:
        by_bucket[_gradient_bucket(s)].append(s)
    strata: list[ExperimentalGradientStratum] = []
    for bucket in buckets:
        items = by_bucket[bucket]
        if not items:
            continue
        med_signed: dict[str, float] = {}
        med_abs: dict[str, float] = {}
        for method in all_method_names:
            errs = [
                s.reference_moving_s[method] / s.moving_time_s - 1.0
                for s in items
                if method in s.reference_moving_s
            ]
            if errs:
                arr = np.asarray(errs, dtype=np.float64)
                med_signed[method] = float(np.median(arr))
                med_abs[method] = float(np.median(np.abs(arr)))
            else:
                med_signed[method] = float("nan")
                med_abs[method] = float("nan")
        strata.append(
            ExperimentalGradientStratum(
                bucket=bucket,
                count=len(items),
                median_errors=med_signed,
                median_abs_errors=med_abs,
            )
        )

    # Rank on the tracks every method could estimate: the rows above use each
    # method's own tracks, and a method refused on the hardest tracks would
    # look better than the rest only because it skipped them.
    common = [
        s for s in samples if all(m in s.reference_moving_s for m in all_method_names)
    ]
    ranked = {
        m: _route_grouped_loo_fit(common, m, min_groups=min_groups)[2]
        for m in all_method_names
    }
    valid_meds = [v for v in ranked.values() if v is not None]
    lowest: tuple[str, ...] = ()
    if valid_meds:
        best = min(valid_meds)
        lowest = tuple(
            m for m, v in ranked.items() if v is not None and v <= best + tie_error
        )

    tobler_rej = summarize_tobler_rejected(
        samples,
        elevation_source=elevation_source,
        min_groups=min_groups,
        bootstrap_resamples=bootstrap_resamples,
        bootstrap_seed=bootstrap_seed,
    )

    return ExperimentalComparisonReport(
        dataset_id=entry.dataset_id,
        dataset_name=entry.name,
        licence=entry.expected_licence,
        attribution_text=entry.attribution_text,
        source_url=entry.source_url,
        generated_at_utc=timestamp,
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        elevation_source=elevation_source,
        subset_label=subset_label,
        n_activities=len(samples),
        n_groups=len(by_group),
        route_grouped=route_grouped,
        lowest_methods=lowest,
        rows=tuple(rows),
        gradient_strata=tuple(strata),
        tobler_rejected=tobler_rej,
        ranked_count=len(common),
    )


def _fmt_signed(v: float) -> str:
    return "n/a" if math.isnan(v) else f"{v * 100.0:+.1f}%"


def _fmt_abs(v: float | None) -> str:
    return "n/a" if v is None or math.isnan(v) else f"{v * 100.0:.1f}%"


def _fmt_mult(v: float | None) -> str:
    return "n/a" if v is None or math.isnan(v) else f"{v:.3f}x"


def _fmt_ci(ci: BootstrapCI | None) -> str:
    return "n/a" if ci is None else f"[{_fmt_signed(ci.low)}, {_fmt_signed(ci.high)}]"


def format_experimental_text(report: ExperimentalComparisonReport) -> str:
    """Format a concise terminal summary of the method experiment."""
    lines = [
        f"Dataset:   {report.dataset_id} ({report.dataset_name})",
        f"Elevation: {report.elevation_source} | Subset: {report.subset_label}",
        f"Samples:   {report.n_activities} activities, {report.n_groups} groups",
        "",
        "Method              Status        Published Med (95% CI)            "
        "Mult    LOO MedAE  LOO MaxAE",
    ]
    for r in report.rows:
        tag = "experimental" if r.is_experimental else "built-in"
        med_ci = (
            f"{_fmt_signed(r.as_published.median)} {_fmt_ci(r.published_median_ci)}"
        )
        lines.append(
            f"{r.method:<19} {tag:<12}  {med_ci:<32}  "
            f"{_fmt_mult(r.fitted_multiplier):>6}  "
            f"{_fmt_abs(r.validated_median_abs_error):>9}  "
            f"{_fmt_abs(r.validated_max_abs_error):>9}"
        )
    if report.lowest_methods:
        lines.append(
            f"\nLowest validated error on the {report.ranked_count} tracks every "
            f"method could estimate: {', '.join(report.lowest_methods)}"
        )
    return "\n".join(lines)


def _markdown_rows(rows: Sequence[ExperimentalMethodRow]) -> list[str]:
    lines = [
        "| Method | Source | n | As-published median (95% CI) | IQR (P25 -- P75) "
        "| Fitted mult | LOO MedAE | LOO MaxAE |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        src = "experimental" if r.is_experimental else "ALPHA built-in"
        d = r.as_published
        med_cell = f"{_fmt_signed(d.median)} {_fmt_ci(r.published_median_ci)}"
        lines.append(
            f"| `{r.method}` | {src} | {r.n_used} | {med_cell} "
            f"| {_fmt_signed(d.p25)} -- {_fmt_signed(d.p75)} "
            f"| {_fmt_mult(r.fitted_multiplier)} "
            f"| {_fmt_abs(r.validated_median_abs_error)} "
            f"| {_fmt_abs(r.validated_max_abs_error)} |"
        )
    return lines


def _markdown_gradient_table(
    strata: Sequence[ExperimentalGradientStratum],
) -> list[str]:
    if not strata:
        return []
    all_methods = (*alpha.SCENARIO_METHODS, *EXPERIMENTAL_METHODS)
    header = " | ".join(f"`{m}`" for m in all_methods)
    sep = "|".join(["---:"] * len(all_methods))
    lines = [
        "### Gradient-stratified as-published accuracy (median signed error / MAE)",
        "",
        f"| Avg climb gradient | n | {header} |",
        f"|---|---:|{sep}|",
    ]
    for s in strata:
        cells = [
            f"{_fmt_signed(s.median_errors[m])} "
            f"(MAE {_fmt_abs(s.median_abs_errors[m])})"
            for m in all_methods
        ]
        lines.append(f"| {s.bucket} | {s.count} | {' | '.join(cells)} |")
    lines.append("")
    return lines


def _markdown_tobler_rejected(rej: ToblerRejectedSummary) -> list[str]:
    lines = [
        f"### Tobler-rejected tracks (`>100%` slope bins, "
        f"{rej.rejected_count} of {rej.total_count} {rej.elevation_source} tracks)",
        "",
        f"ALPHA {alpha.__version__} refuses `tobler` on profiles containing 50 m "
        f"bins steeper "
        f"than 100%. Of these {rej.rejected_count} tracks, "
        f"{rej.spike_flagged_count} also carried `ELEVATION_SPIKE_DETECTED` "
        f"(median max-bin slope `{rej.max_bin_slope_median_pct:.0f}%`, "
        f"worst `{rej.max_bin_slope_max_pct:.0f}%`). Non-failing methods "
        "evaluated independently on these tracks:",
        "",
        *_markdown_rows(rej.rows),
        "",
    ]
    return lines


def format_experimental_markdown(
    reports: Sequence[ExperimentalComparisonReport],
) -> str:
    """Render an aggregate-only Markdown report for experimental method runs."""
    if not reports:
        return ""
    head = reports[0]
    lines = [
        f"# Experimental Duration Methods (Munter & Campbell 2019) --- "
        f"`{head.dataset_id}`",
        "",
        "Experiment-first evaluation of **Munter's rule** and **Campbell et al. "
        "(2019)** alongside ALPHA's four built-in methods (`din33466`, "
        "`naismith_langmuir`, `tobler`, `swiss`) via `alpha.library`.",
        "Contains zero coordinates, track names, hike dates, or individual records.",
        "",
        "## Provenance and candidate formulas",
        "",
        f"- **Dataset:** {head.dataset_name} (`{head.dataset_id}`)",
        f"- **Licence:** {head.licence}",
    ]
    if head.source_url:
        lines.append(f"- **Source:** {head.source_url}")
    if head.attribution_text:
        lines.append(f"- **Attribution:** {head.attribution_text}")
    lines.extend(
        [
            f"- **Evaluated (UTC):** {head.generated_at_utc}",
            f"- **ALPHA version:** `{head.alpha_version}` "
            f"(algorithm `{head.algorithm_version}`)",
            "- **`munter`:** Werner Munter (*3x3 Lawinen*), applied per 50 m "
            "profile step: uphill/flat `(dx_km + dh_m / 100) / 4` h, downhill "
            "`(dx_km + |dh_m| / 100) / 6` h.",
            "- **`campbell_2019_10`:** Campbell, Dennison, Butler & Page (2019), "
            "*Applied Geography* 106, Table 2, 10th percentile modified Lorentzian "
            "(hiking pace, 4.75 km/h flat, slope clamped to +/-30 deg).",
            "- **`campbell_2019_50`:** Campbell et al. (2019), Table 2, 50th "
            "percentile modified Lorentzian (overall Strava foot-travel median, "
            "9.19 km/h flat, slope clamped to +/-30 deg).",
            "",
        ]
    )

    for rep in reports:
        lines.extend(
            [
                f"## {rep.elevation_source} elevation --- {rep.subset_label} "
                f"(n = {rep.n_activities}, groups = {rep.n_groups})",
                "",
                *_markdown_rows(rep.rows),
                "",
            ]
        )
        if rep.lowest_methods:
            lowest = ", ".join(f"`{m}`" for m in rep.lowest_methods)
            lines.append(
                f"**Lowest validated error on the {rep.ranked_count} tracks every "
                f"method could estimate (within 1 percentage point):** {lowest}"
            )
            lines.append("")
        if rep.gradient_strata:
            lines.extend(_markdown_gradient_table(rep.gradient_strata))
        if rep.tobler_rejected is not None:
            lines.extend(_markdown_tobler_rejected(rep.tobler_rejected))

    return "\n".join(lines)


def filter_spike_free(
    samples: Sequence[ExperimentalTrackSample],
) -> tuple[ExperimentalTrackSample, ...]:
    """Return samples without ``ELEVATION_SPIKE_DETECTED``."""
    return tuple(s for s in samples if ELEVATION_SPIKE_WARNING not in s.warning_codes)
