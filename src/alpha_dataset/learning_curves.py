"""Phase 4 personal-fit learning curves and provisional threshold checks.

Evaluates:
1. Route-grouped vs ungrouped validation on real repeated trails (ADR-032).
2. Out-of-sample learning curves for ``fit_speed_multiplier`` (ADR-016,
   5-route gate) and ``fit_split_speeds`` (ADR-017, 8-route gate) as a
   function of the number of training route groups ``n``.
3. Sensitivity to ALPHA's provisional thresholds: ``moving_min_speed_m_s``
   (default 0.3 m/s) and ``RouteGroupParams.min_share`` (default 0.8).

All outputs are strictly aggregate-only (no coordinates, names, or dates).
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np

from alpha_dataset.alpha_api import alpha
from alpha_dataset.benchmarks import ELEVATION_SPIKE_WARNING, exclude_warning
from alpha_dataset.manifest import DatasetEntry
from alpha_dataset.screening import ScreenedTrack, screen_bytes

DEFAULT_TRAIN_GROUP_COUNTS: tuple[int, ...] = (3, 5, 8, 12, 16, 20, 24)
DEFAULT_MOVING_SPEED_THRESHOLDS_M_S: tuple[float, ...] = (0.2, 0.3, 0.4, 0.5)
DEFAULT_OVERLAP_THRESHOLDS: tuple[float, ...] = (0.7, 0.8, 0.9)


@dataclass(frozen=True)
class RepeatStructureSummary:
    """Aggregate summary of repeat-route group sizes (no track identifiers)."""

    n_activities: int
    n_groups: int
    singleton_groups: int
    multi_repeat_groups: int
    max_group_size: int
    median_repeat_group_size: float | None


@dataclass(frozen=True)
class GroupingComparisonRow:
    """Comparison of route-grouped vs ungrouped LOO validation for one model."""

    model: str
    grouped_status: str
    grouped_folds: int | None
    grouped_medae: float | None
    grouped_maxae: float | None
    ungrouped_status: str
    ungrouped_folds: int | None
    ungrouped_medae: float | None
    ungrouped_maxae: float | None


@dataclass(frozen=True)
class LearningCurvePoint:
    """Out-of-sample error distribution for one model at ``n_train_groups``."""

    model: str
    n_train_groups: int
    n_trials: int
    fitted_trials: int
    oos_medae_median: float | None
    oos_medae_p25: float | None
    oos_medae_p75: float | None
    oos_medae_p90: float | None


@dataclass(frozen=True)
class MovingSpeedSensitivityRow:
    """Aggregate impact of ``AnalysisParams.moving_min_speed_m_s``."""

    moving_min_speed_m_s: float
    eligible_count: int
    clean_count: int
    median_moving_time_s: float | None
    multiplier: float | None
    loo_medae: float | None


@dataclass(frozen=True)
class OverlapSensitivityRow:
    """Aggregate impact of ``RouteGroupParams.min_share``."""

    min_share: float
    n_groups: int
    singleton_groups: int
    multi_repeat_groups: int
    max_group_size: int
    multiplier_loo_medae: float | None
    split_loo_medae: float | None


@dataclass(frozen=True)
class LearningCurveReport:
    """Aggregate-only Phase 4 learning-curve and threshold report."""

    dataset_id: str
    dataset_name: str
    licence: str
    attribution_text: str | None
    source_url: str | None
    generated_at_utc: str
    alpha_version: str
    algorithm_version: str
    subset_label: str
    n_trials: int
    seed: int
    repeats: RepeatStructureSummary
    grouping_comparison: tuple[GroupingComparisonRow, ...]
    multiplier_curve: tuple[LearningCurvePoint, ...]
    split_curve: tuple[LearningCurvePoint, ...]
    moving_speed_sensitivity: tuple[MovingSpeedSensitivityRow, ...] = ()
    overlap_sensitivity: tuple[OverlapSensitivityRow, ...] = ()


def _predict_din_moving_s(
    sample: alpha.ActivitySample, assumptions: alpha.DinAssumptions
) -> float:
    """Predict moving time (s) using DIN 33466 (ADR-005) and fitted speeds."""
    t_h = 3600.0 * sample.distance_m / assumptions.horizontal_speed_m_h
    t_v = 3600.0 * (
        sample.ascent_m / assumptions.ascent_rate_m_h
        + sample.descent_m / assumptions.descent_rate_m_h
    )
    return max(t_h, t_v) + 0.5 * min(t_h, t_v)


def _oos_medae(
    test_samples: Sequence[alpha.ActivitySample], assumptions: alpha.DinAssumptions
) -> float:
    errs = [
        abs(_predict_din_moving_s(s, assumptions) / s.moving_time_s - 1.0)
        for s in test_samples
    ]
    return float(np.median(np.asarray(errs, dtype=np.float64)))


def _summarize_repeats(
    samples: Sequence[alpha.ActivitySample],
) -> RepeatStructureSummary:
    counts = Counter(s.group for s in samples)
    sizes = list(counts.values())
    multi = [c for c in sizes if c > 1]
    return RepeatStructureSummary(
        n_activities=len(samples),
        n_groups=len(counts),
        singleton_groups=sum(1 for c in sizes if c == 1),
        multi_repeat_groups=len(multi),
        max_group_size=max(sizes) if sizes else 0,
        median_repeat_group_size=(
            float(np.median(np.asarray(multi, dtype=np.float64))) if multi else None
        ),
    )


def _ungrouped_samples(
    samples: Sequence[alpha.ActivitySample],
) -> list[alpha.ActivitySample]:
    return [
        alpha.ActivitySample(
            track_id=s.track_id,
            group=s.track_id,
            name=s.name,
            started_at_utc=s.started_at_utc,
            distance_m=s.distance_m,
            ascent_m=s.ascent_m,
            descent_m=s.descent_m,
            moving_time_s=s.moving_time_s,
            effort=s.effort,
        )
        for s in samples
    ]


def _compare_grouping(
    samples: list[alpha.ActivitySample],
) -> tuple[GroupingComparisonRow, ...]:
    ungrouped = _ungrouped_samples(samples)

    mg = alpha.fit_speed_multiplier(samples)
    mu = alpha.fit_speed_multiplier(ungrouped)
    sg = alpha.fit_split_speeds(samples)
    su = alpha.fit_split_speeds(ungrouped)

    return (
        GroupingComparisonRow(
            model="fit_speed_multiplier",
            grouped_status=str(mg.status.value),
            grouped_folds=mg.validation.folds if mg.validation is not None else None,
            grouped_medae=(
                float(mg.validation.median_abs_error)
                if mg.validation is not None
                else None
            ),
            grouped_maxae=(
                float(mg.validation.max_abs_error)
                if mg.validation is not None
                else None
            ),
            ungrouped_status=str(mu.status.value),
            ungrouped_folds=mu.validation.folds if mu.validation is not None else None,
            ungrouped_medae=(
                float(mu.validation.median_abs_error)
                if mu.validation is not None
                else None
            ),
            ungrouped_maxae=(
                float(mu.validation.max_abs_error)
                if mu.validation is not None
                else None
            ),
        ),
        GroupingComparisonRow(
            model="fit_split_speeds",
            grouped_status=str(sg.status.value),
            grouped_folds=sg.validation.folds if sg.validation is not None else None,
            grouped_medae=(
                float(sg.validation.median_abs_error)
                if sg.validation is not None
                else None
            ),
            grouped_maxae=(
                float(sg.validation.max_abs_error)
                if sg.validation is not None
                else None
            ),
            ungrouped_status=str(su.status.value),
            ungrouped_folds=su.validation.folds if su.validation is not None else None,
            ungrouped_medae=(
                float(su.validation.median_abs_error)
                if su.validation is not None
                else None
            ),
            ungrouped_maxae=(
                float(su.validation.max_abs_error)
                if su.validation is not None
                else None
            ),
        ),
    )


def _summarize_curve_point(
    model: str,
    n_train_groups: int,
    n_trials: int,
    oos_errors: Sequence[float],
) -> LearningCurvePoint:
    if not oos_errors:
        return LearningCurvePoint(
            model=model,
            n_train_groups=n_train_groups,
            n_trials=n_trials,
            fitted_trials=0,
            oos_medae_median=None,
            oos_medae_p25=None,
            oos_medae_p75=None,
            oos_medae_p90=None,
        )
    arr = np.asarray(oos_errors, dtype=np.float64)
    p25, med, p75, p90 = np.percentile(arr, [25, 50, 75, 90])
    return LearningCurvePoint(
        model=model,
        n_train_groups=n_train_groups,
        n_trials=n_trials,
        fitted_trials=len(oos_errors),
        oos_medae_median=float(med),
        oos_medae_p25=float(p25),
        oos_medae_p75=float(p75),
        oos_medae_p90=float(p90),
    )


def evaluate_learning_curves(
    tracks: Sequence[ScreenedTrack],
    entry: DatasetEntry,
    *,
    subset_label: str = "clean (excluding ELEVATION_SPIKE_DETECTED)",
    train_group_counts: Sequence[int] = DEFAULT_TRAIN_GROUP_COUNTS,
    n_trials: int = 50,
    seed: int = 42,
    moving_speed_sensitivity: Sequence[MovingSpeedSensitivityRow] = (),
    overlap_sensitivity: Sequence[OverlapSensitivityRow] = (),
    generated_at_utc: str | None = None,
) -> LearningCurveReport:
    """Compute route-grouped learning curves for personal-fit models."""
    timestamp = (
        generated_at_utc
        if generated_at_utc is not None
        else datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    samples = [t.sample for t in tracks]
    repeats = _summarize_repeats(samples)
    grouping_comparison = _compare_grouping(samples)

    by_group: dict[int, list[alpha.ActivitySample]] = {}
    for sample in samples:
        by_group.setdefault(sample.group, []).append(sample)
    group_ids = sorted(by_group)
    n_groups = len(group_ids)

    rng = np.random.default_rng(seed)
    mult_points: list[LearningCurvePoint] = []
    split_points: list[LearningCurvePoint] = []

    for n_train in train_group_counts:
        if n_train < 2 or n_train >= n_groups:
            continue
        # Lower min_groups only when probing below ALPHA's provisional 5/8 gates
        # so we can measure whether those gates are well-calibrated.
        probe_params = alpha.BaselineParams(
            min_groups=min(n_train, 5),
            split_min_groups=min(n_train, 8),
        )
        mult_errs: list[float] = []
        split_errs: list[float] = []

        for _ in range(n_trials):
            chosen_idx = rng.choice(n_groups, size=n_train, replace=False)
            train_group_set = {group_ids[int(i)] for i in chosen_idx}
            train_samples = [
                s for g in train_group_set for s in by_group[g]
            ]
            test_samples = [
                s
                for g in group_ids
                if g not in train_group_set
                for s in by_group[g]
            ]

            mfit = alpha.fit_speed_multiplier(train_samples, params=probe_params)
            if mfit.assumptions is not None:
                mult_errs.append(_oos_medae(test_samples, mfit.assumptions))

            sfit = alpha.fit_split_speeds(train_samples, params=probe_params)
            if sfit.assumptions is not None:
                split_errs.append(_oos_medae(test_samples, sfit.assumptions))

        mult_points.append(
            _summarize_curve_point("fit_speed_multiplier", n_train, n_trials, mult_errs)
        )
        split_points.append(
            _summarize_curve_point("fit_split_speeds", n_train, n_trials, split_errs)
        )

    return LearningCurveReport(
        dataset_id=entry.dataset_id,
        dataset_name=entry.name,
        licence=entry.expected_licence,
        attribution_text=entry.attribution_text,
        source_url=entry.source_url,
        generated_at_utc=timestamp,
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        subset_label=subset_label,
        n_trials=n_trials,
        seed=seed,
        repeats=repeats,
        grouping_comparison=grouping_comparison,
        multiplier_curve=tuple(mult_points),
        split_curve=tuple(split_points),
        moving_speed_sensitivity=tuple(moving_speed_sensitivity),
        overlap_sensitivity=tuple(overlap_sensitivity),
    )


def sweep_moving_speed_threshold(
    items: Sequence[tuple[str, bytes]],
    *,
    group_by_index: dict[int, int] | None = None,
    thresholds_m_s: Sequence[float] = DEFAULT_MOVING_SPEED_THRESHOLDS_M_S,
) -> tuple[MovingSpeedSensitivityRow, ...]:
    """Measure sensitivity to ``AnalysisParams.moving_min_speed_m_s``."""
    rows: list[MovingSpeedSensitivityRow] = []
    for speed_m_s in thresholds_m_s:
        params = alpha.AnalysisParams(moving_min_speed_m_s=speed_m_s)
        screened = screen_bytes(items, analysis_params=params)
        clean = exclude_warning(screened.eligible, ELEVATION_SPIKE_WARNING)
        samples: list[alpha.ActivitySample] = []
        for t in clean:
            grp = (
                group_by_index.get(t.track_index, t.sample.group)
                if group_by_index is not None
                else t.sample.group
            )
            samples.append(
                alpha.ActivitySample(
                    track_id=t.sample.track_id,
                    group=grp,
                    name=None,
                    started_at_utc=None,
                    distance_m=t.distance_m,
                    ascent_m=t.ascent_m,
                    descent_m=t.descent_m,
                    moving_time_s=t.moving_time_s,
                )
            )
        mfit = alpha.fit_speed_multiplier(samples) if samples else None
        med_time = (
            float(np.median(np.asarray([t.moving_time_s for t in clean])))
            if clean
            else None
        )
        rows.append(
            MovingSpeedSensitivityRow(
                moving_min_speed_m_s=speed_m_s,
                eligible_count=len(screened.eligible),
                clean_count=len(clean),
                median_moving_time_s=med_time,
                multiplier=(
                    float(mfit.multiplier)
                    if mfit is not None and mfit.multiplier is not None
                    else None
                ),
                loo_medae=(
                    float(mfit.validation.median_abs_error)
                    if mfit is not None and mfit.validation is not None
                    else None
                ),
            )
        )
    return tuple(rows)


def sweep_overlap_threshold(
    items: Iterable[tuple[str, bytes]],
    *,
    clean_tracks: Sequence[ScreenedTrack],
    thresholds: Sequence[float] = DEFAULT_OVERLAP_THRESHOLDS,
) -> tuple[OverlapSensitivityRow, ...]:
    """Measure sensitivity to ``RouteGroupParams.min_share`` (default 0.8)."""
    clean_ids = {t.track_index for t in clean_tracks}
    tracks_for_grouping: list[tuple[int, alpha.Track]] = []
    next_id = 1
    for file_name, raw in items:
        try:
            doc = alpha.read_file(raw, file_name)
        except alpha.GpxReadError:
            continue
        for source_track in doc.tracks:
            analysis = alpha.analyse(source_track.track)
            sample_or_reason = alpha.sample_from_summary(
                analysis.summary, track_id=next_id, group=next_id
            )
            if isinstance(sample_or_reason, str):
                continue
            if next_id in clean_ids:
                tracks_for_grouping.append((next_id, source_track.track))
            next_id += 1

    rows: list[OverlapSensitivityRow] = []
    for min_share in thresholds:
        rg_params = alpha.RouteGroupParams(min_share=min_share)
        groups = alpha.route_groups(tracks_for_grouping, params=rg_params)
        group_by_track: dict[int, int] = {}
        for gid, rg in enumerate(groups, start=1):
            for member in rg.members:
                group_by_track[member.track_id] = gid

        regrouped_samples = [
            alpha.ActivitySample(
                track_id=t.sample.track_id,
                group=group_by_track.get(t.track_index, t.track_index),
                name=None,
                started_at_utc=None,
                distance_m=t.distance_m,
                ascent_m=t.ascent_m,
                descent_m=t.descent_m,
                moving_time_s=t.moving_time_s,
            )
            for t in clean_tracks
        ]
        summary = _summarize_repeats(regrouped_samples)
        mfit = alpha.fit_speed_multiplier(regrouped_samples)
        sfit = alpha.fit_split_speeds(regrouped_samples)
        rows.append(
            OverlapSensitivityRow(
                min_share=min_share,
                n_groups=summary.n_groups,
                singleton_groups=summary.singleton_groups,
                multi_repeat_groups=summary.multi_repeat_groups,
                max_group_size=summary.max_group_size,
                multiplier_loo_medae=(
                    float(mfit.validation.median_abs_error)
                    if mfit.validation is not None
                    else None
                ),
                split_loo_medae=(
                    float(sfit.validation.median_abs_error)
                    if sfit.validation is not None
                    else None
                ),
            )
        )
    return tuple(rows)


def _fmt_pct(value: float | None) -> str:
    if value is None or np.isnan(value):
        return "n/a"
    return f"{value * 100.0:.1f}%"


def _fmt_mult(value: float | None) -> str:
    if value is None or np.isnan(value):
        return "n/a"
    return f"{value:.3f}x"


def format_learning_curves_text(report: LearningCurveReport) -> str:
    """Format a concise terminal summary of Phase 4 learning curves."""
    r = report.repeats
    lines = [
        f"Dataset:  {report.dataset_id} ({report.dataset_name})",
        f"Subset:   {report.subset_label}",
        f"ALPHA:    {report.alpha_version} (algorithm {report.algorithm_version})",
        f"Repeats:  {r.n_activities} activities in {r.n_groups} route groups "
        f"({r.multi_repeat_groups} repeated, {r.singleton_groups} singletons, "
        f"max={r.max_group_size})",
        "",
        "Route-grouped vs ungrouped LOO validation:",
    ]
    for row in report.grouping_comparison:
        lines.append(
            f"  {row.model:<22} grouped={_fmt_pct(row.grouped_medae)} "
            f"(folds={row.grouped_folds})  "
            f"ungrouped={_fmt_pct(row.ungrouped_medae)} (folds={row.ungrouped_folds})"
        )

    for title, curve in (
        (
            "fit_speed_multiplier learning curve (ADR-016, 5-route gate):",
            report.multiplier_curve,
        ),
        (
            "fit_split_speeds learning curve (ADR-017, 8-route gate):",
            report.split_curve,
        ),
    ):
        lines.extend(["", title])
        lines.append("  n_groups  fitted    OOS MedAE (med)  IQR (P25..P75)   P90")
        for pt in curve:
            fit_pct = 100.0 * pt.fitted_trials / pt.n_trials if pt.n_trials else 0.0
            iqr = f"{_fmt_pct(pt.oos_medae_p25)}..{_fmt_pct(pt.oos_medae_p75)}"
            lines.append(
                f"  {pt.n_train_groups:>8}  {fit_pct:>5.0f}%    "
                f"{_fmt_pct(pt.oos_medae_median):>15}  {iqr:<15}  "
                f"{_fmt_pct(pt.oos_medae_p90)}"
            )
    return "\n".join(lines)


def _markdown_curve_table(curve: Sequence[LearningCurvePoint]) -> list[str]:
    lines = [
        "| Training route groups ($n$) | Fit rate | OOS MedAE (median) "
        "| OOS MedAE IQR (P25 -- P75) | OOS MedAE P90 |",
        "|---:|---:|---:|---:|---:|",
    ]
    for pt in curve:
        fit_rate = (
            f"{100.0 * pt.fitted_trials / pt.n_trials:.0f}% "
            f"({pt.fitted_trials}/{pt.n_trials})"
            if pt.n_trials
            else "n/a"
        )
        lines.append(
            f"| {pt.n_train_groups} | {fit_rate} "
            f"| {_fmt_pct(pt.oos_medae_median)} "
            f"| {_fmt_pct(pt.oos_medae_p25)} -- {_fmt_pct(pt.oos_medae_p75)} "
            f"| {_fmt_pct(pt.oos_medae_p90)} |"
        )
    return lines


def format_learning_curves_markdown(report: LearningCurveReport) -> str:
    """Render an aggregate-only Markdown Phase 4 learning-curve report."""
    r = report.repeats
    lines = [
        f"# Personal Fit Learning Curves & Repeated Routes --- `{report.dataset_id}`",
        "",
        "Aggregate-only evaluation of `alpha.library.route_groups` (ADR-032), "
        "`fit_speed_multiplier` (ADR-016), and `fit_split_speeds` (ADR-017).",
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
    median_repeat_str = (
        f"{r.median_repeat_group_size:.1f}"
        if r.median_repeat_group_size is not None
        else "n/a"
    )
    lines.extend(
        [
            f"- **Evaluated (UTC):** {report.generated_at_utc}",
            f"- **ALPHA version:** `{report.alpha_version}` "
            f"(algorithm `{report.algorithm_version}`)",
            f"- **Subset:** {report.subset_label}",
            f"- **Monte Carlo trials per $n$:** {report.n_trials} "
            f"(deterministic seed `{report.seed}`, route-grouped train/test splits)",
            "",
            "## Repeat-route structure (`alpha.library.route_groups`, "
            "default `min_share=0.8`)",
            "",
            "| Metric | Value |",
            "|---|---:|",
            f"| Activities in subset | {r.n_activities} |",
            f"| Distinct route groups | {r.n_groups} |",
            f"| Multi-repeat route groups | {r.multi_repeat_groups} |",
            f"| Singleton route groups | {r.singleton_groups} |",
            f"| Largest group size | {r.max_group_size} |",
            f"| Median size of multi-repeat groups | {median_repeat_str} |",
            "",
            "## Route-grouped vs ungrouped LOO validation",
            "",
            "Compares leave-one-route-group-out validation (ADR-032) against "
            "naive per-track LOO where repeated walks of the same trail appear in "
            "both training and test sets.",
            "",
            "| Model | Route-grouped LOO MedAE | Route-grouped MaxAE "
            "| Ungrouped LOO MedAE | Ungrouped MaxAE |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for row in report.grouping_comparison:
        lines.append(
            f"| `{row.model}` "
            f"| {_fmt_pct(row.grouped_medae)} ({row.grouped_folds} folds) "
            f"| {_fmt_pct(row.grouped_maxae)} "
            f"| {_fmt_pct(row.ungrouped_medae)} ({row.ungrouped_folds} folds) "
            f"| {_fmt_pct(row.ungrouped_maxae)} |"
        )

    lines.extend(
        [
            "",
            "## Learning curve: `fit_speed_multiplier` "
            "(ADR-016, provisional 5-route gate)",
            "",
            *_markdown_curve_table(report.multiplier_curve),
            "",
            "## Learning curve: `fit_split_speeds` "
            "(ADR-017, provisional 8-route gate)",
            "",
            *_markdown_curve_table(report.split_curve),
            "",
        ]
    )

    if report.moving_speed_sensitivity:
        lines.extend(
            [
                "## Provisional threshold check: `moving_min_speed_m_s` "
                "(default `0.3 m/s`)",
                "",
                "| `moving_min_speed_m_s` | Eligible | Clean "
                "| Median moving time (min) "
                "| Fitted DIN multiplier | Route-grouped LOO MedAE |",
                "|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for ms in report.moving_speed_sensitivity:
            med_min = (
                f"{ms.median_moving_time_s / 60.0:.2f}"
                if ms.median_moving_time_s is not None
                else "n/a"
            )
            lines.append(
                f"| {ms.moving_min_speed_m_s:.1f} | {ms.eligible_count} "
                f"| {ms.clean_count} | {med_min} | {_fmt_mult(ms.multiplier)} "
                f"| {_fmt_pct(ms.loo_medae)} |"
            )
        lines.append("")

    if report.overlap_sensitivity:
        lines.extend(
            [
                "## Provisional threshold check: `RouteGroupParams.min_share` "
                "(default `0.8`)",
                "",
                "| `min_share` | Distinct groups | Multi-repeat | Singletons "
                "| Max group size | Multiplier LOO MedAE | Split LOO MedAE |",
                "|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for ov in report.overlap_sensitivity:
            lines.append(
                f"| {ov.min_share:.1f} | {ov.n_groups} | {ov.multi_repeat_groups} "
                f"| {ov.singleton_groups} | {ov.max_group_size} "
                f"| {_fmt_pct(ov.multiplier_loo_medae)} "
                f"| {_fmt_pct(ov.split_loo_medae)} |"
            )
        lines.append("")

    return "\n".join(lines)
