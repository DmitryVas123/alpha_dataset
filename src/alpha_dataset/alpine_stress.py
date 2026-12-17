"""Steep alpine synthetic stress-test for built-in and experimental duration methods.

Evaluates ALPHA's four built-in methods (``din33466``, ``naismith_langmuir``,
``tobler``, ``swiss``) alongside ``munter``, ``campbell_2019_10``, and
``campbell_2019_50`` across steep alpine terrain regimes (up to 40% / ~22 deg):

1. **Canonical archetype divergence:** compares predicted moving times (min) and
   ratios vs DIN 33466 on 7 noise-free profiles (flat, rolling, moderate loop,
   steep summit, very steep ridge, pure climb, pure descent).
2. **Cross-model LOO shape matrix:** generates an 18-route diverse alpine suite
   (2%--40% slopes, loops, climbs, descents) under three independent true pace
   laws (``din33466``, ``tobler``, ``campbell_2019_10``) with 5% log-normal
   hike noise and measures route-grouped LOO MedAE after fitting a single speed
   multiplier.

Strictly pure/offline, calling only ``alpha.library`` (ADR-045).
"""

import math
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np

from alpha_dataset.alpha_api import alpha
from alpha_dataset.experimental_methods import (
    EXPERIMENTAL_METHODS,
    ExperimentalTrackSample,
    _route_grouped_loo_fit,
    experimental_reference_times,
)

ALL_STRESS_METHODS: tuple[str, ...] = (*alpha.SCENARIO_METHODS, *EXPERIMENTAL_METHODS)
CROSS_MODEL_TRUTHS: tuple[str, ...] = ("din33466", "tobler", "campbell_2019_10")


@dataclass(frozen=True)
class AlpineArchetype:
    """One synthetic alpine terrain archetype built from 50 m profile bins."""

    name: str
    description: str
    distance_m: float
    ascent_m: float
    descent_m: float
    max_slope_pct: float
    inputs: alpha.ScenarioInputs


@dataclass(frozen=True)
class ArchetypeResult:
    """Predicted moving times (s) for all 7 methods on one archetype."""

    archetype: AlpineArchetype
    times_s: dict[str, float]


@dataclass(frozen=True)
class CrossModelCell:
    """Route-grouped LOO MedAE / MaxAE for ``method`` under ``truth_method``."""

    truth_method: str
    method: str
    fitted_multiplier: float
    loo_medae: float
    loo_maxae: float


@dataclass(frozen=True)
class AlpineStressReport:
    """Aggregate steep-alpine stress-test report."""

    alpha_version: str
    algorithm_version: str
    generated_at_utc: str
    seed: int
    noise_sd: float
    n_suite_routes: int
    archetype_results: tuple[ArchetypeResult, ...]
    cross_model_cells: tuple[CrossModelCell, ...]


def _build_steps(segments: tuple[tuple[float, float], ...]) -> alpha.ScenarioInputs:
    """Expand ``(distance_m, elev_change_m)`` segments into 50 m profile bins."""
    steps: list[tuple[float, float]] = []
    total_d = 0.0
    total_up = 0.0
    total_down = 0.0
    for seg_d, seg_dh in segments:
        if seg_d <= 0.0:
            continue
        n_bins = max(1, round(seg_d / 50.0))
        dx = seg_d / n_bins
        dh = seg_dh / n_bins
        for _ in range(n_bins):
            steps.append((dx, dh))
        total_d += seg_d
        if seg_dh > 0.0:
            total_up += seg_dh
        else:
            total_down += -seg_dh
    return alpha.ScenarioInputs(
        distance_m=total_d,
        ascent_m=total_up,
        descent_m=total_down,
        steps=tuple(steps),
    )


def canonical_alpine_archetypes() -> tuple[AlpineArchetype, ...]:
    """Return 7 canonical terrain archetypes from flat valley to 40% alpine ridge."""
    specs: tuple[tuple[str, str, tuple[tuple[float, float], ...]], ...] = (
        ("Flat valley", "10 km, 0% slope", ((10_000.0, 0.0),)),
        (
            "Rolling trail (HikeAlong-like)",
            "10 km, +/-250 m (5% / 2.9 deg)",
            ((5_000.0, 250.0), (5_000.0, -250.0)),
        ),
        (
            "Moderate mountain loop",
            "12 km, +/-800 m (13.3% / 7.6 deg)",
            ((6_000.0, 800.0), (6_000.0, -800.0)),
        ),
        (
            "Steep alpine summit",
            "10 km, +/-1200 m (24% / 13.5 deg)",
            ((5_000.0, 1_200.0), (5_000.0, -1_200.0)),
        ),
        (
            "Very steep alpine ridge",
            "6 km, +/-1200 m (40% / 21.8 deg)",
            ((3_000.0, 1_200.0), (3_000.0, -1_200.0)),
        ),
        (
            "Pure steep climb",
            "4 km, +1000 m (+25% / +14.0 deg)",
            ((4_000.0, 1_000.0),),
        ),
        (
            "Pure steep descent",
            "4 km, -1000 m (-25% / -14.0 deg)",
            ((4_000.0, -1_000.0),),
        ),
    )
    out: list[AlpineArchetype] = []
    for name, desc, segs in specs:
        inp = _build_steps(segs)
        max_slope = max(
            (abs(dh) / dx * 100.0 for dx, dh in inp.steps if dx > 0.0), default=0.0
        )
        out.append(
            AlpineArchetype(
                name=name,
                description=desc,
                distance_m=inp.distance_m,
                ascent_m=inp.ascent_m,
                descent_m=inp.descent_m,
                max_slope_pct=max_slope,
                inputs=inp,
            )
        )
    return tuple(out)


def _diverse_alpine_suite() -> tuple[alpha.ScenarioInputs, ...]:
    """Return 18 diverse alpine profiles spanning 2%--40% slopes and asymmetries."""
    specs: tuple[tuple[tuple[float, float], ...], ...] = (
        # Flat & rolling
        ((8_000.0, 0.0),),
        ((5_000.0, 150.0), (5_000.0, -150.0)),
        ((6_000.0, 300.0), (6_000.0, -300.0)),
        # Moderate mountain loops (8%--16%)
        ((4_000.0, 400.0), (4_000.0, -400.0)),
        ((5_000.0, 600.0), (5_000.0, -600.0)),
        ((6_000.0, 900.0), (6_000.0, -900.0)),
        ((2_000.0, 0.0), (4_000.0, 650.0), (4_000.0, -650.0), (2_000.0, 0.0)),
        # Steep alpine out-and-back & loops (20%--40%)
        ((4_000.0, 850.0), (4_000.0, -850.0)),
        ((5_000.0, 1_200.0), (5_000.0, -1_200.0)),
        ((3_500.0, 1_050.0), (3_500.0, -1_050.0)),
        ((3_000.0, 1_100.0), (3_000.0, -1_100.0)),
        ((3_000.0, 1_200.0), (3_000.0, -1_200.0)),
        # Asymmetric loops (steep climb + gentle descent, and vice versa)
        ((3_000.0, 900.0), (6_000.0, -900.0)),
        ((6_000.0, 900.0), (3_000.0, -900.0)),
        ((2_500.0, 950.0), (5_000.0, -950.0)),
        ((5_000.0, 950.0), (2_500.0, -950.0)),
        # Pure climb & pure descent (cable-car / hut-to-valley days)
        ((4_000.0, 1_000.0),),
        ((4_000.0, -1_000.0),),
    )
    return tuple(_build_steps(s) for s in specs)


def _all_method_times(
    inputs: alpha.ScenarioInputs, reference_din: alpha.DinAssumptions
) -> dict[str, float]:
    builtin = dict(alpha.method_reference_times(inputs, reference_din))
    exp = experimental_reference_times(inputs)
    return {**builtin, **exp}


def run_alpine_stress_test(
    *,
    seed: int = 42,
    noise_sd: float = 0.05,
    generated_at_utc: str | None = None,
) -> AlpineStressReport:
    """Run the canonical archetype comparison and 3-truth cross-model LOO matrix."""
    timestamp = (
        generated_at_utc
        if generated_at_utc is not None
        else datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    reference_din = alpha.din_assumptions()

    archetype_results = tuple(
        ArchetypeResult(
            archetype=arch,
            times_s=_all_method_times(arch.inputs, reference_din),
        )
        for arch in canonical_alpine_archetypes()
    )

    suite = _diverse_alpine_suite()
    suite_refs = [_all_method_times(inp, reference_din) for inp in suite]
    rng = np.random.default_rng(seed)

    cells: list[CrossModelCell] = []
    for truth_method in CROSS_MODEL_TRUTHS:
        noise = np.exp(rng.normal(0.0, noise_sd, size=len(suite)))
        samples = [
            ExperimentalTrackSample(
                track_index=idx,
                group=idx,
                moving_time_s=refs[truth_method] * float(noise[idx - 1]),
                warning_codes=(),
                reference_moving_s=refs,
            )
            for idx, refs in enumerate(suite_refs, start=1)
        ]
        for method in ALL_STRESS_METHODS:
            mult, _folds, medae, maxae = _route_grouped_loo_fit(
                samples, method, min_groups=5
            )
            assert mult is not None and medae is not None and maxae is not None
            cells.append(
                CrossModelCell(
                    truth_method=truth_method,
                    method=method,
                    fitted_multiplier=mult,
                    loo_medae=medae,
                    loo_maxae=maxae,
                )
            )

    return AlpineStressReport(
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        generated_at_utc=timestamp,
        seed=seed,
        noise_sd=noise_sd,
        n_suite_routes=len(suite),
        archetype_results=archetype_results,
        cross_model_cells=tuple(cells),
    )


def format_alpine_stress_text(report: AlpineStressReport) -> str:
    """Format a concise terminal summary of the steep alpine stress-test."""
    lines = [
        f"Steep Alpine Synthetic Stress-Test (ALPHA {report.alpha_version})",
        "",
        "Archetype predicted moving time (min):",
        "Archetype                       DIN    N-L    Tobler Swiss  "
        "Munter C19-10 C19-50",
    ]
    for res in report.archetype_results:
        mins = [res.times_s[m] / 60.0 for m in ALL_STRESS_METHODS]
        vals = " ".join(f"{v:6.1f}" for v in mins)
        lines.append(f"{res.archetype.name:<31} {vals}")

    lines.extend(
        [
            "",
            f"Cross-model LOO MedAE on {report.n_suite_routes} alpine routes "
            f"(noise_sd={report.noise_sd:.2f}):",
            "Method              Truth=DIN    Truth=Tobler  Truth=Campbell10",
        ]
    )
    by_key = {(c.truth_method, c.method): c for c in report.cross_model_cells}
    for m in ALL_STRESS_METHODS:
        cells = [by_key[(t, m)] for t in CROSS_MODEL_TRUTHS]
        row = "   ".join(
            f"{c.loo_medae * 100.0:5.1f}% (max {c.loo_maxae * 100.0:4.1f}%)"
            for c in cells
        )
        lines.append(f"{m:<19} {row}")
    return "\n".join(lines)


def format_alpine_stress_markdown(report: AlpineStressReport) -> str:
    """Render an aggregate Markdown report for the steep alpine stress-test."""
    lines = [
        "# Steep Alpine Synthetic Stress-Test --- Built-in vs Munter & Campbell (2019)",
        "",
        "Synthetic stress-test evaluating how ALPHA's four built-in methods "
        "(`din33466`, `naismith_langmuir`, `tobler`, `swiss`) and three experimental "
        "candidates (`munter`, `campbell_2019_10`, `campbell_2019_50`) diverge on "
        "steep alpine terrain (up to 40% / ~22 deg slopes), asymmetric loops, and "
        "pure climbs/descents.",
        "",
        f"- **ALPHA version:** `{report.alpha_version}` "
        f"(algorithm `{report.algorithm_version}`)",
        f"- **Generated (UTC):** {report.generated_at_utc}",
        f"- **Synthetic suite:** {report.n_suite_routes} routes (2%--40% slopes), "
        f"noise_sd=`{report.noise_sd:.2f}`, seed=`{report.seed}`",
        "",
        "## 1. Canonical alpine archetypes "
        "(predicted moving time in minutes, and ratio vs DIN)",
        "",
        "| Archetype | Profile | `din33466` | `naismith_langmuir` | `tobler` "
        "| `swiss` | `munter` | `campbell_2019_10` | `campbell_2019_50` |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for res in report.archetype_results:
        din_s = res.times_s["din33466"]
        cells = []
        for m in ALL_STRESS_METHODS:
            t_min = res.times_s[m] / 60.0
            ratio = res.times_s[m] / din_s
            if m == "din33466":
                cells.append(f"{t_min:.0f} min")
            else:
                cells.append(f"{t_min:.0f} ({ratio:.2f}x)")
        lines.append(
            f"| {res.archetype.name} | {res.archetype.description} "
            f"| {' | '.join(cells)} |"
        )

    lines.extend(
        [
            "",
            "## 2. Cross-model LOO shape matrix (18 alpine routes, 2%--40% slopes)",
            "",
            "Each column generates true moving times from one pace law (plus 5% "
            "log-normal hike noise) and evaluates all 7 methods via route-grouped "
            "leave-one-out validation after fitting a single speed multiplier. "
            "Off-diagonal cells isolate pure **slope-curve disagreement** (bias "
            "is absorbed by the multiplier).",
            "",
            "| Candidate method | True hiker = `din33466` (LOO MedAE / MaxAE) "
            "| True hiker = `tobler` (LOO MedAE / MaxAE) "
            "| True hiker = `campbell_2019_10` (LOO MedAE / MaxAE) |",
            "|---|---:|---:|---:|",
        ]
    )
    by_key = {(c.truth_method, c.method): c for c in report.cross_model_cells}
    for m in ALL_STRESS_METHODS:
        vals = []
        for t in CROSS_MODEL_TRUTHS:
            c = by_key[(t, m)]
            med = f"{c.loo_medae * 100.0:.1f}%"
            mx = f"{c.loo_maxae * 100.0:.1f}%"
            vals.append(f"{med} / {mx}" if not math.isnan(c.loo_medae) else "n/a")
        lines.append(f"| `{m}` | {' | '.join(vals)} |")

    lines.extend(
        [
            "",
            "## 3. Running on local held-out `owner_heldout` tracks",
            "",
            "Once local `.gpx`/`.fit` files are placed in "
            "`data/raw/owner_heldout/` (git-ignored), run (writing to "
            "git-ignored `reports/local/`):",
            "",
            "```bash",
            "alpha-dataset experiment-methods owner_heldout --elevation both "
            "--group-routes --report-out reports/local/owner_heldout_experiment.md",
            "```",
            "",
        ]
    )
    return "\n".join(lines)
