"""Recovery of known speeds on generated hikes (plan step 1.6).

Invented loop hikes are walked by a hiker whose speeds are known: DIN 33466
with the horizontal speed times ``horizontal_factor`` and both vertical
rates times ``vertical_factor``. Each hike's moving time is ALPHA's own DIN
time for its totals at those speeds, times a log-normal noise per hike; the
time is spread along the points in proportion to each step's DIN time. The
hikes then go through the same screening and fits as the public data
(``screen_bytes`` with route grouping, ``fit_speed_multiplier``,
``fit_split_speeds``), and the fitted factors are compared with the truth.

What this checks: the pipeline (reading, analysis, moving time, route
grouping, both fits) returns the speeds it was given. What it cannot check:
whether DIN describes real hikers; that is the public-data benchmark.

Limits of the generator: climbs and descents at a constant slope of 3 to
15 % with flat stretches between them, so a slow climber (vertical factor
0.8) stays above ALPHA's moving threshold (0.3 m/s in 3D, ADR-007); no
stops, no GPS noise beyond a slow drift of a few metres across the line,
no elevation noise.
"""

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import numpy as np

from alpha_dataset.alpha_api import alpha
from alpha_dataset.screening import ScreeningReport, screen_bytes

# DIN 33466 standard speeds (m/h), as alpha.din_assumptions() defaults.
_H, _U, _D = 4000.0, 300.0, 500.0
_STEP_M = 3.0  # about 3 s apart: ALPHA's 20 s speed window needs neighbours
_MIN_SLOPE, _MAX_SLOPE = 0.03, 0.15


@dataclass(frozen=True)
class Truth:
    horizontal_factor: float
    vertical_factor: float
    noise_sd: float = 0.05  # standard deviation of ln(time noise) per hike

    @property
    def label(self) -> str:
        return f"flat x{self.horizontal_factor:g}, vertical x{self.vertical_factor:g}"


@dataclass(frozen=True)
class RecoveryRun:
    truth: Truth
    seed: int
    n_routes: int
    repeats: int
    groups_found: int
    eligible: int
    rejected: dict[str, int]
    multiplier: float | None  # fit_speed_multiplier; None when not fitted
    multiplier_interval: tuple[float, float] | None
    horizontal_factor: float | None  # fit_split_speeds
    vertical_factor: float | None
    split_status: str


@dataclass(frozen=True)
class RecoveryRow:
    truth: Truth
    runs: tuple[RecoveryRun, ...]

    def _errors(self, values: Sequence[float | None], target: float) -> list[float]:
        return [abs(v / target - 1) for v in values if v is not None]

    @property
    def multiplier_target(self) -> float | None:
        """A single factor is only the truth when both factors are equal."""
        t = self.truth
        if t.horizontal_factor != t.vertical_factor:
            return None
        return t.horizontal_factor

    def multiplier_errors(self) -> list[float]:
        target = self.multiplier_target
        if target is None:
            return []
        return self._errors([r.multiplier for r in self.runs], target)

    def multiplier_coverage(self) -> float | None:
        target = self.multiplier_target
        inside = [
            lo <= target <= hi
            for r in self.runs
            if target is not None and r.multiplier_interval is not None
            for lo, hi in [r.multiplier_interval]
        ]
        return sum(inside) / len(inside) if inside else None

    def horizontal_errors(self) -> list[float]:
        return self._errors(
            [r.horizontal_factor for r in self.runs], self.truth.horizontal_factor
        )

    def vertical_errors(self) -> list[float]:
        return self._errors(
            [r.vertical_factor for r in self.runs], self.truth.vertical_factor
        )


@dataclass(frozen=True)
class RecoveryReport:
    alpha_version: str
    algorithm_version: str
    n_routes: int
    repeats: int
    seeds: tuple[int, ...]
    rows: tuple[RecoveryRow, ...]


DEFAULT_TRUTHS = (
    Truth(1.0, 1.0),
    Truth(0.8, 0.8),
    Truth(1.3, 1.3),
    Truth(1.2, 0.8),
    Truth(0.9, 1.25),
)


@dataclass(frozen=True)
class _Route:
    lat0: float
    lon0: float
    length_m: float
    slope: float  # of every climb and descent
    climbing_share: float  # share of the length on climbs or descents
    humps: int

    @property
    def ascent_m(self) -> float:
        return self.slope * self.climbing_share * self.length_m / 2

    def elevation(self, s: np.ndarray) -> np.ndarray:
        """``humps`` tents of equal height, each up then down at ``slope``,
        centred in equal parts of the route, flat between them."""
        part = self.length_m / self.humps
        half = self.climbing_share * part / 2  # one climb's length
        x = np.mod(s, part) - (part / 2 - half)  # from the climb's foot
        rise = np.clip(np.minimum(x, 2 * half - x), 0, None) * self.slope
        return np.asarray(1000 + rise, dtype=np.float64)


def _routes(rng: np.random.Generator, n_routes: int) -> list[_Route]:
    out = []
    for k in range(n_routes):
        # Routes 0.2 degrees apart: never within reach of each other.
        out.append(
            _Route(
                lat0=46.0 + 0.2 * k,
                lon0=10.0,
                length_m=float(rng.uniform(6000, 18000)),
                slope=float(rng.uniform(_MIN_SLOPE, _MAX_SLOPE)),
                climbing_share=float(rng.uniform(0.2, 0.9)),
                humps=int(rng.integers(1, 4)),
            )
        )
    return out


def _din_step_s(dx: np.ndarray, dz: np.ndarray, truth: Truth) -> np.ndarray:
    h = dx / (_H * truth.horizontal_factor) * 3600
    up = np.maximum(dz, 0) / (_U * truth.vertical_factor)
    down = np.maximum(-dz, 0) / (_D * truth.vertical_factor)
    v = (up + down) * 3600
    return np.asarray(np.maximum(h, v) + np.minimum(h, v) / 2, dtype=np.float64)


def _gpx(lat: np.ndarray, lon: np.ndarray, ele: np.ndarray, t: np.ndarray) -> bytes:
    start = datetime(2030, 6, 1, 7, 0, tzinfo=UTC)
    rows = []
    for la, lo, e, s in zip(
        lat.tolist(), lon.tolist(), ele.tolist(), t.tolist(), strict=True
    ):
        ts = (start + timedelta(seconds=s)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        rows.append(
            f'<trkpt lat="{la:.7f}" lon="{lo:.7f}"><ele>{e:.2f}</ele>'
            f"<time>{ts}</time></trkpt>"
        )
    body = "".join(rows)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<gpx version="1.1" creator="alpha-dataset synthetic" '
        'xmlns="http://www.topografix.com/GPX/1/1">'
        "<trk><type>hiking</type><trkseg>" + body + "</trkseg></trk></gpx>"
    ).encode("utf-8")


def _din_total_s(
    length_m: float, ascent_m: float, descent_m: float, truth: Truth
) -> float:
    """ALPHA's DIN 33466 moving time for these totals at the true speeds."""
    speeds = alpha.din_assumptions(
        horizontal_speed_m_h=_H * truth.horizontal_factor,
        ascent_rate_m_h=_U * truth.vertical_factor,
        descent_rate_m_h=_D * truth.vertical_factor,
    )
    inputs = alpha.ScenarioInputs(length_m, ascent_m, descent_m)
    din = alpha.SCENARIO_METHODS["din33466"]
    return float(din.breakdown(inputs, speeds, 1.0).moving_s)


def generate_hikes(
    truth: Truth, *, seed: int, n_routes: int, repeats: int
) -> list[tuple[str, bytes]]:
    """``n_routes * repeats`` GPX files: each route walked ``repeats`` times."""
    rng = np.random.default_rng(seed)
    files: list[tuple[str, bytes]] = []
    for k, route in enumerate(_routes(rng, n_routes)):
        n = int(route.length_m // _STEP_M) + 1
        s = np.linspace(0.0, route.length_m, n)
        ele = route.elevation(s)
        # A circle of the route's length; metres to degrees near lat0.
        radius = route.length_m / (2 * np.pi)
        angle = 2 * np.pi * s / route.length_m
        m_per_deg_lat = 111_132.0
        m_per_deg_lon = 111_320.0 * math.cos(math.radians(route.lat0))
        for r in range(repeats):
            # GPS error drifts slowly: a smooth wave across the line (up to
            # 3 m, wavelength 150-400 m), different on every walk. Independent
            # noise per point would add length that no real track has.
            wavelength = rng.uniform(150, 400)
            jitter = rng.uniform(1, 3) * np.sin(
                2 * np.pi * s / wavelength + rng.uniform(0, 2 * np.pi)
            )
            rad = radius + jitter
            lat = route.lat0 + rad * np.sin(angle) / m_per_deg_lat
            lon = route.lon0 + rad * (1 - np.cos(angle)) / m_per_deg_lon
            dz = np.diff(ele)
            dx = np.full(n - 1, route.length_m / (n - 1))
            step = _din_step_s(dx, dz, truth)
            total = _din_total_s(
                route.length_m, route.ascent_m, route.ascent_m, truth
            ) * math.exp(rng.normal(0, truth.noise_sd))
            t = np.concatenate(([0.0], np.cumsum(step / step.sum() * total)))
            files.append((f"synthetic_{k:02d}_{r}.gpx", _gpx(lat, lon, ele, t)))
    return files


def _interval(fit: object) -> tuple[float, float] | None:
    value = getattr(fit, "average_interval", None)
    if value is None:
        return None
    lo, hi = value
    return float(lo), float(hi)


def run_recovery(
    truth: Truth, *, seed: int, n_routes: int, repeats: int
) -> RecoveryRun:
    files = generate_hikes(truth, seed=seed, n_routes=n_routes, repeats=repeats)
    report: ScreeningReport = screen_bytes(files, group_routes=True)
    samples = [t.sample for t in report.eligible]
    groups = Counter(s.group for s in samples)
    multiplier = alpha.fit_speed_multiplier(samples)
    split = alpha.fit_split_speeds(samples)
    fitted = str(multiplier.status) == "fitted"
    split_fitted = str(split.status) == "fitted"
    return RecoveryRun(
        truth=truth,
        seed=seed,
        n_routes=n_routes,
        repeats=repeats,
        groups_found=len(groups),
        eligible=len(samples),
        rejected=report.rejection_reasons,
        multiplier=float(multiplier.multiplier)
        if fitted and multiplier.multiplier
        else None,
        multiplier_interval=_interval(multiplier) if fitted else None,
        horizontal_factor=float(split.horizontal_factor)
        if split_fitted and split.horizontal_factor
        else None,
        vertical_factor=float(split.vertical_factor)
        if split_fitted and split.vertical_factor
        else None,
        split_status=str(split.status),
    )


def evaluate_recovery(
    truths: Sequence[Truth] = DEFAULT_TRUTHS,
    *,
    seeds: Sequence[int] = tuple(range(5)),
    n_routes: int = 12,
    repeats: int = 2,
) -> RecoveryReport:
    rows = tuple(
        RecoveryRow(
            truth,
            tuple(
                run_recovery(truth, seed=s, n_routes=n_routes, repeats=repeats)
                for s in seeds
            ),
        )
        for truth in truths
    )
    return RecoveryReport(
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        n_routes=n_routes,
        repeats=repeats,
        seeds=tuple(seeds),
        rows=rows,
    )


def _pct(values: Sequence[float], q: float) -> str:
    if not values:
        return "-"
    return f"{float(np.quantile(values, q)) * 100:.1f}%"


def format_recovery_markdown(report: RecoveryReport) -> str:
    lines = [
        "# Recovery of known speeds on generated hikes",
        "",
        f"- ALPHA `{report.alpha_version}`, algorithm `{report.algorithm_version}`",
        f"- {report.n_routes} invented routes, each walked {report.repeats} times; "
        f"seeds {', '.join(str(s) for s in report.seeds)}",
        "- Each hike's moving time is ALPHA's DIN 33466 time at the true speeds, "
        "times log-normal noise (sd 0.05 of ln time); climbs at 3-15 % with "
        "flat between, no stops.",
        "- Errors are |fitted / true - 1|, median and maximum over the seeds.",
        "",
        "| Truth | Groups found / routes | One factor: median, max error | "
        "Truth in 95 % interval | Flat factor: median, max | "
        "Vertical factor: median, max |",
        "|---|---|---|---|---|---|",
    ]
    for row in report.rows:
        found = sorted({r.groups_found for r in row.runs})
        m_err = row.multiplier_errors()
        coverage = row.multiplier_coverage()
        h_err, v_err = row.horizontal_errors(), row.vertical_errors()
        lines.append(
            f"| {row.truth.label} | {'/'.join(str(g) for g in found)} / "
            f"{report.n_routes} | "
            + (
                f"{_pct(m_err, 0.5)}, {_pct(m_err, 1.0)}"
                if row.multiplier_target is not None
                else "not one factor"
            )
            + f" | {'-' if coverage is None else f'{coverage * 100:.0f}%'} | "
            f"{_pct(h_err, 0.5)}, {_pct(h_err, 1.0)} | "
            f"{_pct(v_err, 0.5)}, {_pct(v_err, 1.0)} |"
        )
    rejected = Counter[str]()
    for row in report.rows:
        for run in row.runs:
            rejected.update(run.rejected)
    lines += [
        "",
        "Rejected hikes: "
        + (", ".join(f"{k}: {v}" for k, v in sorted(rejected.items())) or "none"),
        "",
        "Generated data only: this checks that the pipeline returns the speeds "
        "it was given, not that DIN describes real hikers.",
        "",
    ]
    return "\n".join(lines)
