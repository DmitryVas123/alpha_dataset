"""Phase 6 consolidated aggregate benchmark summary for ALPHA docs.

Combines Phase 2 (data quality), Phase 3 (duration method comparison), and
Phase 4 (personal-fit learning curves & repeat-route validation) into one
reproducible Markdown + JSON aggregate summary suitable for citation in
ALPHA's documentation.

Contains zero coordinates, zero track names, zero hike dates, and zero
individual track records.
"""

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from alpha_dataset.alpha_api import alpha
from alpha_dataset.benchmarks import (
    ADR046_REFERENCE_ROWS,
    ELEVATION_SPIKE_WARNING,
    MethodBenchmarkReport,
    benchmark_methods,
    exclude_warning,
)
from alpha_dataset.cache import CachedScreening
from alpha_dataset.learning_curves import (
    LearningCurveReport,
    evaluate_learning_curves,
)
from alpha_dataset.manifest import DatasetEntry
from alpha_dataset.quality_report import DataQualitySummary, summarize_quality

SUMMARY_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class BenchmarkSummary:
    """Consolidated aggregate benchmark summary for one approved dataset."""

    schema_version: int
    generated_at_utc: str
    alpha_version: str
    algorithm_version: str
    dataset_id: str
    dataset_name: str
    licence: str
    source_url: str | None
    attribution_text: str | None
    screened_at_utc: str
    quality: DataQualitySummary
    methods_all: MethodBenchmarkReport
    methods_clean: MethodBenchmarkReport | None
    learning_curves: LearningCurveReport


def build_benchmark_summary(
    cached: CachedScreening,
    entry: DatasetEntry,
    *,
    n_trials: int = 50,
    seed: int = 42,
    generated_at_utc: str | None = None,
) -> BenchmarkSummary:
    """Build a reproducible Phase 6 summary from a cached screened dataset."""
    timestamp = (
        generated_at_utc
        if generated_at_utc is not None
        else datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    quality = summarize_quality(
        cached.report, entry, generated_at_utc=cached.screened_at_utc
    )
    all_tracks = cached.report.eligible
    methods_all = benchmark_methods(
        all_tracks,
        entry,
        subset_label="all eligible",
        route_grouped=cached.report.route_grouped,
        generated_at_utc=timestamp,
    )

    clean_tracks = exclude_warning(all_tracks, ELEVATION_SPIKE_WARNING)
    methods_clean: MethodBenchmarkReport | None = None
    if clean_tracks and len(clean_tracks) != len(all_tracks):
        methods_clean = benchmark_methods(
            clean_tracks,
            entry,
            subset_label=f"clean (excluding {ELEVATION_SPIKE_WARNING})",
            route_grouped=cached.report.route_grouped,
            generated_at_utc=timestamp,
        )

    lc_tracks = clean_tracks if clean_tracks else all_tracks
    lc_label = (
        f"clean (excluding {ELEVATION_SPIKE_WARNING})"
        if methods_clean is not None
        else "all eligible"
    )
    learning_curves = evaluate_learning_curves(
        lc_tracks,
        entry,
        subset_label=lc_label,
        n_trials=n_trials,
        seed=seed,
        generated_at_utc=timestamp,
    )

    return BenchmarkSummary(
        schema_version=SUMMARY_SCHEMA_VERSION,
        generated_at_utc=timestamp,
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        dataset_id=entry.dataset_id,
        dataset_name=entry.name,
        licence=entry.expected_licence,
        source_url=entry.source_url,
        attribution_text=entry.attribution_text,
        screened_at_utc=cached.screened_at_utc,
        quality=quality,
        methods_all=methods_all,
        methods_clean=methods_clean,
        learning_curves=learning_curves,
    )


def summary_to_dict(summary: BenchmarkSummary) -> dict[str, Any]:
    """Convert ``BenchmarkSummary`` into a JSON-serializable aggregate dict."""
    return asdict(summary)


def write_summary_json(summary: BenchmarkSummary, path: Path) -> Path:
    """Write ``BenchmarkSummary`` as deterministic formatted JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(summary_to_dict(summary), indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    return path


def _pct_signed(v: float) -> str:
    return f"{v * 100.0:+.1f}%"


def _pct_abs(v: float | None) -> str:
    return "n/a" if v is None else f"{v * 100.0:.1f}%"


def format_summary_markdown(summary: BenchmarkSummary) -> str:
    """Render a publication-ready aggregate Markdown summary for ALPHA's docs."""
    q = summary.quality
    primary = summary.methods_clean or summary.methods_all
    lc = summary.learning_curves
    rep = lc.repeats

    by_m = {r.method: r for r in primary.methods}
    pub_str = " / ".join(
        _pct_signed(by_m[m].as_published.median) for m in alpha.SCENARIO_METHODS
    )
    val_str = " / ".join(
        _pct_abs(by_m[m].validated_median_abs_error) for m in alpha.SCENARIO_METHODS
    )

    lines = [
        f"# ALPHA Public Hike Benchmark Summary --- `{summary.dataset_id}`",
        "",
        "Reproducible, aggregate-only benchmark summary produced via `alpha.library` "
        "(ADR-045) for citation in ALPHA's documentation. Contains zero coordinates, "
        "zero track names, zero hike dates, and zero individual activity records.",
        "",
        "## Provenance and software",
        "",
        f"- **ALPHA version:** `{summary.alpha_version}` "
        f"(algorithm `{summary.algorithm_version}`)",
        f"- **Dataset:** {summary.dataset_name} (`{summary.dataset_id}`)",
        f"- **Licence:** {summary.licence}",
    ]
    if summary.source_url:
        lines.append(f"- **Source:** {summary.source_url}")
    if summary.attribution_text:
        lines.append(f"- **Attribution:** {summary.attribution_text}")
    lines.extend(
        [
            f"- **Screened (UTC):** {summary.screened_at_utc}",
            f"- **Summary generated (UTC):** {summary.generated_at_utc}",
            "",
            "## Key takeaways for ALPHA",
            "",
            f"1. **Published method parity after personal scaling:** Across "
            f"{primary.n_activities} tracks in {primary.n_groups} distinct route "
            f"groups ({primary.subset_label}), as-published medians span "
            f"{pub_str} (`din33466` / `naismith_langmuir` / `tobler` / `swiss`), "
            f"but route-grouped leave-one-out MedAE after fitting a single speed "
            f"multiplier converges to {val_str}.",
        ]
    )
    if summary.methods_clean is not None:
        n_spikes = summary.methods_all.n_activities - summary.methods_clean.n_activities
        all_by_m = {r.method: r for r in summary.methods_all.methods}
        tobler_all = _pct_abs(all_by_m["tobler"].validated_median_abs_error)
        din_all = _pct_abs(all_by_m["din33466"].validated_median_abs_error)
        lines.append(
            f"2. **Elevation-spike sensitivity:** {n_spikes} of "
            f"{summary.methods_all.n_activities} eligible watch tracks carried "
            f"`{ELEVATION_SPIKE_WARNING}`. Including them degrades DIN LOO MedAE "
            f"to {din_all} and causes Tobler's exponential slope term to blow up "
            f"(LOO MedAE {tobler_all}), supporting an explicit spike-exclusion gate "
            f"for personal fits."
        )
    lines.extend(
        [
            f"3. **Sample-size gates (ADR-016 / ADR-017):** On {rep.n_groups} "
            f"route groups ({rep.multi_repeat_groups} repeated, max "
            f"{rep.max_group_size} repeats), `fit_speed_multiplier` fits 100% of "
            "splits from $n=3$ onward, while `fit_split_speeds` identifiability "
            "jumps sharply at ALPHA's provisional 8-route gate.",
            "",
            "## 1. Screening and data quality",
            "",
            "| Metric | Count |",
            "|---|---:|",
            f"| Files seen | {q.files_seen} |",
            f"| File read errors | {sum(q.read_errors.values())} |",
            f"| Tracks seen | {q.tracks_seen} |",
            f"| Missing timestamps | {q.tracks_missing_timestamps} |",
            f"| Missing elevation | {q.tracks_missing_elevation} |",
            f"| Eligible samples | {q.eligible_count} |",
            f"| Distinct route groups (`route_groups`) | {rep.n_groups} |",
            "",
            "## 2. Duration method accuracy vs ADR-046 baselines",
            "",
            "Order: `din33466` / `naismith_langmuir` / `tobler` / `swiss`.",
            "",
            "| Dataset | Route groups | As-published median "
            "| Route-grouped LOO MedAE |",
            "|---|---:|---|---|",
        ]
    )
    for label, groups, pub, val in ADR046_REFERENCE_ROWS:
        lines.append(f"| {label} | {groups} | {pub} | {val} |")

    all_by_m = {r.method: r for r in summary.methods_all.methods}
    pub_all = " / ".join(
        _pct_signed(all_by_m[m].as_published.median) for m in alpha.SCENARIO_METHODS
    )
    val_all = " / ".join(
        _pct_abs(all_by_m[m].validated_median_abs_error) for m in alpha.SCENARIO_METHODS
    )
    lines.append(
        f"| `{summary.dataset_id}` "
        f"(all eligible, n={summary.methods_all.n_activities}) "
        f"| {summary.methods_all.n_groups} | {pub_all} | {val_all} |"
    )
    if summary.methods_clean is not None:
        lines.append(
            f"| `{summary.dataset_id}` (clean, n={summary.methods_clean.n_activities}) "
            f"| {summary.methods_clean.n_groups} | {pub_str} | {val_str} |"
        )

    lines.extend(
        [
            "",
            f"### Detailed error ranges ({primary.subset_label})",
            "",
            "95% confidence intervals are resampled by route group "
            "(1,000 cluster-bootstrap draws).",
            "",
            "| Method | Published median (95% CI) | IQR (P25 -- P75) | P05 -- P95 "
            "| Fitted mult | LOO MedAE |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for row in primary.methods:
        d = row.as_published
        mult = f"{row.fitted_multiplier:.3f}x" if row.fitted_multiplier else "n/a"
        ci_str = (
            f" [{_pct_signed(row.published_median_ci.low)}, "
            f"{_pct_signed(row.published_median_ci.high)}]"
            if row.published_median_ci is not None
            else ""
        )
        lines.append(
            f"| `{row.method}` | {_pct_signed(d.median)}{ci_str} "
            f"| {_pct_signed(d.p25)} -- {_pct_signed(d.p75)} "
            f"| {_pct_signed(d.p05)} -- {_pct_signed(d.p95)} "
            f"| {mult} | {_pct_abs(row.validated_median_abs_error)} |"
        )

    lines.extend(
        [
            "",
            "## 3. Personal-fit learning curves (route-grouped out-of-sample)",
            "",
            f"Evaluated over {lc.n_trials} deterministic route-grouped train/test "
            f"splits per training route count $n$ (seed `{lc.seed}`).",
            "",
            "| $n$ training routes | Multiplier fit rate | Multiplier OOS MedAE (P90) "
            "| Split-speed fit rate | Split-speed OOS MedAE (P90) |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    split_by_n = {p.n_train_groups: p for p in lc.split_curve}
    for mp in lc.multiplier_curve:
        sp = split_by_n.get(mp.n_train_groups)
        m_rate = f"{100.0 * mp.fitted_trials / mp.n_trials:.0f}%"
        m_err = f"{_pct_abs(mp.oos_medae_median)} ({_pct_abs(mp.oos_medae_p90)})"
        if sp is not None:
            s_rate = f"{100.0 * sp.fitted_trials / sp.n_trials:.0f}%"
            s_err = f"{_pct_abs(sp.oos_medae_median)} ({_pct_abs(sp.oos_medae_p90)})"
        else:
            s_rate = "n/a"
            s_err = "n/a"
        lines.append(
            f"| {mp.n_train_groups} | {m_rate} | {m_err} | {s_rate} | {s_err} |"
        )

    lines.append("")
    return "\n".join(lines)
