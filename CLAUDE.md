# ALPHA Dataset --- Instructions for AI Coding Assistants

This repository benchmarks [ALPHA](../gpx_model) on public hike collections and
produces aggregate-only reports.

Read [README.md](README.md), [PLAN.md](PLAN.md), and [DATASETS.md](DATASETS.md)
before non-trivial work.

## Non-negotiable rules

1. **Only `alpha.library` (ADR-045):**
   - All imports from `alpha` go through `alpha_dataset.alpha_api`, which imports
     only `from alpha import library as alpha`.
   - Never import `alpha.domain`, `alpha.gpx`, `alpha.fit`, `alpha.modelling`,
     `alpha.persistence`, or any other internal ALPHA module directly.
   - `tests/test_architecture.py` enforces this.
2. **Never commit third-party tracks or coordinates:**
   - Raw files (`*.gpx`, `*.fit`, `*.fit.gz`, archives) live only in `data/raw/`
     (git-ignored).
   - Never write coordinates, individual track names, hike dates, or per-hike
     locations into committed code, tests, logs, or `reports/`.
   - Published reports contain aggregate statistics only: sample counts,
     rejection reasons/counts, medians, percentiles, error ranges, and dataset
     attribution.
3. **Check licence and timestamps before downloading:**
   - A dataset's status in [DATASETS.md](DATASETS.md) and `manifest.py` must be
     `approved` (licence verified, attribution noted, timestamp presence checked)
     before running download or benchmark pipelines on it.
   - Never scrape or bypass licence terms.
4. **Garmin FIT SDK isolation (ADR-041):**
   - `garmin_fit_sdk` is an optional extra (`fit-check`) used only for
     independent cross-checking of ALPHA's FIT reader.
   - Keep any import of `garmin_fit_sdk` isolated in a dedicated `fit_check`
     module; never require it for core tests or GPX benchmarks.
5. **Engineering standards (matching ALPHA):**
   - Python 3.12+, strict mypy, Ruff lint & format (`ruff check .`,
     `ruff format --check .`, `line-length = 88`), pytest.
   - SI units internally with units in field names (`distance_m`, `ascent_m`,
     `moving_time_s`).
   - Read GPX/FIT files as `bytes`, never text mode.
   - Missing values are `None`/NaN, never `0`.
   - Never silently drop tracks: count and report every read error and
     `sample_from_summary` rejection reason.
   - Tests must never use the network and must use small synthetic fixtures only.
