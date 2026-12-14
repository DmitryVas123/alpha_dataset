# ALPHA Dataset --- Public Hike Benchmarks

Benchmark and evaluation repository for [ALPHA](../gpx_model) (`alpha-gpx >=0.5.0,<0.6.0`).

ALPHA's speeds, thresholds, and duration methods are calibrated and tested on a small
set of personal activities and synthetic hikes. This separate repository evaluates
ALPHA's published methods (DIN 33466, Naismith--Langmuir, Tobler, Swiss rule),
personal-fit sample-size gates (ADR-016, ADR-017), and repeat-route detection
(ADR-032, ADR-040) on public hike collections.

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

Requires Python 3.12+ and the sibling `gpx_model` repository (`alpha-gpx 0.5.0`).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ../gpx_model
pip install -e ".[dev]"

# Verify setup and architecture rules
pytest
ruff check
mypy

# Check registered datasets and ALPHA library version
alpha-dataset status
```

## Directory layout

- `src/alpha_dataset/` --- screening, manifest/licence gate, benchmark pipelines, CLI.
- `tests/` --- architecture rules, manifest gate tests, synthetic end-to-end tests.
- `data/raw/` --- local-only downloaded collections (git-ignored).
- `data/cache/` --- local-only per-track metrics cache (git-ignored).
- `reports/` --- aggregate-only benchmark summaries suitable for citation in ALPHA's docs.
