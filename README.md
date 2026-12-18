# ALPHA Dataset --- Public Hike Benchmarks

Benchmark and evaluation repository for [ALPHA](https://github.com/DmitryVas123/alpha_gpx)
(`alpha-gpx` 0.7.0 from PyPI, pinned exactly).

ALPHA's speeds, thresholds, and duration methods are calibrated and tested on a small
set of personal activities and synthetic hikes. This separate repository evaluates
ALPHA's published methods (DIN 33466, Naismith--Langmuir, Tobler, Swiss rule),
DEM elevation replacement (ADR-012), personal-fit sample-size gates (ADR-016,
ADR-017), and repeat-route detection (ADR-032, ADR-040) on verified hike collections.

## Principles and boundaries

1. **Library boundary (ADR-045):** Call `alpha.library` only, pinned to a released
   ALPHA version. Never import internal `alpha.*` modules.
2. **Licence & timestamps first:** Before any collection is downloaded, verify its
   licence/rights, attribution requirements, and whether tracks contain per-point
   timestamps. Record the result in [DATASETS.md](DATASETS.md).
3. **No third-party tracks in the repo or reports:** Downloaded GPX/FIT files live
   only in `data/raw/` (git-ignored). Published reports in `reports/` contain
   aggregate numbers only (sample counts, medians, ranges, error distributions)
   along with dataset name, version/date, and licence attribution --- never
   coordinates, individual tracks, or identifying place/date metadata.
4. **FIT SDK isolation (ADR-041):** If the Garmin FIT SDK is used as an independent
   reference check of ALPHA's FIT reader, it is optional (`pip install -e ".[fit-check]"`)
   and stays strictly in this repository, never in ALPHA.

## Documentation

| Document | Purpose |
|---|---|
| [PLAN.md](PLAN.md) | Phased plan from licence verification to aggregate benchmark report |
| [DATASETS.md](DATASETS.md) | Candidate collections, licence/rights & timestamp checks, attribution |
| [CLAUDE.md](CLAUDE.md) | Rules for AI coding assistants in this repository |

## Quick start

Requires Python 3.12+ (installs `alpha-gpx==0.7.0` from PyPI automatically).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Verify setup and architecture rules
pytest
ruff check .
ruff format --check .
mypy

# Check registered datasets and ALPHA library version
alpha-dataset status
```

## CLI workflow

```bash
# 1. Fetch an approved public dataset into data/raw/<id>/ (git-ignored)
alpha-dataset fetch hikealong

# 2. Screen tracks into data/cache/<id>.json (opt-in repeat-route grouping and DEM)
alpha-dataset screen hikealong --group-routes --report-out reports/hikealong_quality.md
alpha-dataset screen hikealong --elevation dem --group-routes --cache-dir data/cache/dem_run \
  --report-out reports/hikealong_dem_quality.md

# 3. Benchmark published duration methods with 95% route-group bootstrap CIs
alpha-dataset benchmark hikealong --report-out reports/hikealong_methods.md

# 4. Evaluate personal-fit learning curves (5/8-route gates) & provisional thresholds
alpha-dataset learning-curves hikealong --check-thresholds \
  --report-out reports/hikealong_learning_curves.md

# 5. Generate consolidated Markdown + JSON summary for ALPHA's docs
alpha-dataset summary hikealong --md-out reports/benchmark_summary.md \
  --json-out reports/benchmark_summary.json

# 6. Route groups against the log's trail names (needs the fetch's hikes.csv)
alpha-dataset repeats hikealong --report-out reports/hikealong_repeats.md

# 7. Generated hikes with known speeds: do the fits recover them? (offline)
alpha-dataset recovery --report-out reports/synthetic_recovery.md

# 8. Experimental duration methods (Munter & Campbell 2019) + alpine stress-test
alpha-dataset experiment-methods hikealong --elevation both \
  --report-out reports/hikealong_experiment_munter_campbell.md
alpha-dataset alpine-stress --report-out reports/alpine_method_stress.md

# 9. Optional: cross-check ALPHA's FIT reader against garmin-fit-sdk (ADR-041)
pip install -e ".[fit-check]"
alpha-dataset fit-check data/raw/<fit_dir>
```

## Published aggregate reports (`reports/`)

All reports are strictly aggregate-only (zero coordinates, names, dates, or
individual tracks):

| Report | Contents |
|---|---|
| [reports/benchmark_summary.md](reports/benchmark_summary.md) / [.json](reports/benchmark_summary.json) | Consolidated `hikealong` summary for ALPHA's docs (quality, methods + 95% CIs, learning curves) |
| [reports/hikealong_quality.md](reports/hikealong_quality.md) | Recorded-GPS screening counts, warning frequencies, and metric distributions |
| [reports/hikealong_methods.md](reports/hikealong_methods.md) | Published method comparison + 95% route-group bootstrap CIs (all vs spike-free) |
| [reports/hikealong_dem_quality.md](reports/hikealong_dem_quality.md) & [hikealong_dem_methods.md](reports/hikealong_dem_methods.md) | Copernicus DEM GLO-30 (20 m knots) comparison: eliminates Tobler spike blow-up (`75.6%` -> `5.1%` LOO MedAE) |
| [reports/hikealong_learning_curves.md](reports/hikealong_learning_curves.md) | `fit_speed_multiplier` & `fit_split_speeds` learning curves + `moving_min_speed_m_s` & `min_share` sweeps |
| [reports/hikealong_repeats.md](reports/hikealong_repeats.md) | `route_groups` against the log's trail names (neutral labels Trail A, B, ...): pair precision and recall, groups per trail |
| [reports/synthetic_recovery.md](reports/synthetic_recovery.md) | Generated hikes with known DIN factors: how close both fits come to the truth |
| [reports/hikealong_experiment_munter_campbell.md](reports/hikealong_experiment_munter_campbell.md) | Munter's rule & Campbell (2019) vs ALPHA built-ins (recorded + DEM, gradient-stratified, and 19 Tobler-rejected tracks) |
| [reports/alpine_method_stress.md](reports/alpine_method_stress.md) | Steep alpine synthetic stress-test (0%--40% slopes) + 3-truth cross-model LOO shape matrix |

Reports on the owner's own tracks (`owner_heldout`) go to `reports/local/`,
which is git-ignored and never published.

## Directory layout

- `.github/workflows/tests.yml` --- CI running `ruff check`, `ruff format --check`, `mypy`, and `pytest`.
- `src/alpha_dataset/` --- manifest gate, ingestion, screening, DEM sampling, benchmarks, learning curves, isolated FIT cross-check, summary reporting, CLI.
- `tests/` --- architecture rules, manifest gate tests, synthetic offline tests.
- `data/raw/` --- local-only downloaded or held-out collections (git-ignored).
- `data/cache/` --- local-only per-track metrics & DEM tile cache (git-ignored).
- `reports/` --- aggregate-only benchmark summaries suitable for citation in ALPHA's docs.
