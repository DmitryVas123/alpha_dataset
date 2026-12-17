# Plan --- ALPHA Dataset Project

Phased plan derived from `gpx_model/Project_Backlog.md` ("Dataset project" and
"A benchmark summary in ALPHA's docs") and `gpx_model/docs/adr/045-alpha-as-a-library.md`.

## Phase 0 --- Foundation (complete)

- Repository layout, strict `.gitignore`, `pyproject.toml` pinned to
  `alpha-gpx @ git+https://github.com/DmitryVas123/gpx_model.git@v0.5.0`, and
  GitHub Actions CI (`.github/workflows/tests.yml`).
- Single import boundary (`alpha_dataset.alpha_api` -> `alpha.library`) enforced by
  `tests/test_architecture.py`.
- Dataset manifest and licence-approval gate (`manifest.py`, [DATASETS.md](DATASETS.md)).
- Pure screening pipeline (`screening.py`) that reads GPX/FIT bytes via `alpha.library`,
  analyses tracks, records rejection reasons without silent drops, and computes
  published method reference times without retaining coordinates.
- Synthetic end-to-end tests passing under `pytest`, `ruff`, and `mypy --strict`.

## Phase 1 --- Licence, rights, and timestamp verification (complete)

- Verify each candidate collection in [DATASETS.md](DATASETS.md) **before downloading**:
  - **HikeAlong log (`hikealong`):** `approved` (2026-12-14) --- CC BY 4.0 verified
    on `https://hikealongtours.com/data/`, attribution recorded, watch-recorded
    GPX 1.1 per-point timestamps and elevation confirmed.
  - **hikr.org collection on Kaggle (`hikr_kaggle`):** `rejected` (2026-12-14) ---
    `hikr.org/disclaimer.php` reserves all rights and retains copyright with
    individual users, contradicting the third-party CC0 listing on Kaggle.
- Record decisions, dates, and exact attribution text in [DATASETS.md](DATASETS.md)
  and `manifest.py`.

## Phase 2 --- Ingestion, screening, and data-quality report (complete)

- Added licence-gated ingestion (`ingest.py`, `alpha-dataset fetch`), local-only
  JSON summary caching (`cache.py` -> `data/cache/<dataset_id>.json`), and
  aggregate-only data-quality reporting (`quality_report.py`, `--report-out`).
- Screened approved `hikealong` collection (131 GPX files, 0 read errors,
  131/131 eligible samples, 0 missing timestamps/elevation; warnings:
  `KIND_INFERRED` 100%, `GPS_JUMP_DETECTED` 86.3%, `RECORDING_GAP` 31.3%,
  `ELEVATION_SPIKE_DETECTED` 19.1%) into `data/cache/hikealong.json` and
  [reports/hikealong_quality.md](reports/hikealong_quality.md).
- Verified memory and runtime scaling on 2,000 streamed synthetic GPX files
  (no database): 33.79 s (59.2 files/s), 3.66 MiB peak memory, 978 KiB JSON cache.

## Phase 3 --- Duration method benchmark across hikers (complete on `hikealong`)

- Added `benchmarks.py` and `alpha-dataset benchmark` comparing all four published
  methods (`din33466`, `naismith_langmuir`, `tobler`, `swiss`) via
  `alpha.library.compare_methods`, with opt-in `--group-routes` caching in
  `screening.py` / `cache.py`.
- Generated [reports/hikealong_methods.md](reports/hikealong_methods.md)
  (131 activities / 29 route groups via `alpha.library.route_groups`):
  - **Clean subset (106 tracks, excluding 25 `ELEVATION_SPIKE_DETECTED`):**
    as-published median error `+39.0%` (DIN) / `+4.6%` (N--L) / `-3.3%` (Tobler) /
    `+48.8%` (Swiss); route-grouped LOO MedAE after fitting one multiplier:
    `4.4%` / `4.7%` / `4.6%` / `5.0%` (all four within 0.6 pp, closely matching
    ADR-046's owner baseline of `3% / 4% / 3% / 5%`).
  - **All eligible (131 tracks, including elevation spikes):** `tobler`'s
    exponential slope term explodes on spiked profiles (LOO MedAE `75.6%`), while
    `din33466` / `naismith_langmuir` / `swiss` degrade to `12.8%--15.3%` LOO MedAE
    --- highlighting `ELEVATION_SPIKE_DETECTED` as a key exclusion candidate for
    personal fits.
- Note: Multi-hiker cross-person benchmarking can be run with the same pipeline
  once a cleanly licensed multi-hiker collection is approved (since `hikr_kaggle`
  was rejected in Phase 1).

## Phase 4 --- Personal fit learning curves and repeated routes (complete on `hikealong`)

- Added `learning_curves.py` and `alpha-dataset learning-curves` evaluating
  `alpha.library.route_groups` (ADR-032), `fit_speed_multiplier` (ADR-016), and
  `fit_split_speeds` (ADR-017) with route-grouped train/test splits and
  provisional-threshold sweeps (`--check-thresholds`).
- Generated [reports/hikealong_learning_curves.md](reports/hikealong_learning_curves.md)
  (106 clean tracks, 29 route groups, 50 Monte Carlo trials per $n$):
  - **Route-grouped vs ungrouped LOO:** `fit_speed_multiplier` `4.4%` vs `4.4%`;
    `fit_split_speeds` `4.8%` (route-grouped) vs `4.4%` (leaky ungrouped).
  - **5-route gate (`fit_speed_multiplier`):** 100% fit rate at $n \ge 3$; OOS
    MedAE `5.1%` (P90 `7.8%`) at $n=3$ -> `5.0%` (P90 `7.3%`) at $n=5$ -> `4.1%`
    at $n=24$.
  - **8-route gate (`fit_split_speeds`):** Fit rate rises from `50%` ($n=3$, P90
    `11.4%`) and `60%` ($n=5$) to `84%` at $n=8$ (`4.9%` OOS MedAE) and `100%`
    at $n=24$ (`4.3%`), validating the 8-route gate.
  - **Provisional thresholds:** `moving_min_speed_m_s` (`0.2--0.5 m/s`) yields
    `4.3%--4.9%` LOO MedAE (`0.3 m/s` = `4.4%`); `RouteGroupParams.min_share`
    (`0.7 / 0.8 / 0.9`) shifts group count (`19 / 29 / 47`) while LOO MedAE
    remains stable (`4.4%--4.7%`).

## Phase 5 --- Independent FIT reader verification (complete)

- Implemented isolated `fit_check.py` (only module importing `garmin_fit_sdk`,
  enforced by `tests/test_architecture.py` per ADR-041) and `alpha-dataset fit-check`.
- Installed optional `fit-check` extra (`garmin-fit-sdk 21.223.0`) and verified
  synthetic FIT round-trips (points, lat/lon, elevation, timestamps, and timer
  stop/start pause segment splitting) with 0.0 numeric delta against
  `alpha.library.read_file`. Ready to run on any local `.fit`/`.fit.gz` archive.

## Phase 6 --- Aggregate benchmark summary for ALPHA docs (complete)

- Added `summary_report.py` and `alpha-dataset summary` to produce reproducible
  aggregate-only Markdown and JSON summaries combining screening quality,
  duration method comparisons, and personal-fit learning curves.
- Generated [reports/benchmark_summary.md](reports/benchmark_summary.md) and
  [reports/benchmark_summary.json](reports/benchmark_summary.json) for
  `hikealong` (ALPHA `0.5.0`, algorithm `0.3.0`, CC BY 4.0 attribution, zero
  coordinates and zero individual track records), ready for ALPHA's backlog item
  *"A benchmark summary in ALPHA's docs"*.

## Post-v0.1.0 enhancements (complete)

- **DEM elevation replacement (`dem.py`, `--elevation dem`):** Added Copernicus
  DEM GLO-30 20 m knot bilinear sampling (matching ADR-012 while staying
  strictly outside internal `alpha.*` modules). On all 131 `hikealong` tracks
  ([reports/hikealong_dem_methods.md](reports/hikealong_dem_methods.md)), DEM
  elevation reduced `ELEVATION_SPIKE_DETECTED` from `19.1%` to `12.2%`,
  eliminated Tobler's exponential blow-up (`75.6%` -> `5.1%` LOO MedAE), and
  brought DIN 33466 LOO MedAE from `15.3%` to `5.1%`.
- **Uncertainty quantification (`benchmarks.py`, `summary_report.py`):** Added
  95% route-group cluster-bootstrap confidence intervals (1,000 deterministic
  resamples by route group) to all method benchmark tables and JSON summaries.
- **Additional dataset vetting ([DATASETS.md](DATASETS.md), `manifest.py`):**
  Rejected `osf_balearic` (no OSF licence, third-party tracker source) and
  `osm_hiking` (no clear current primary OSMF licence statement for individual
  raw GPX downloads); registered `owner_heldout` as a local-only held-out test
  set and documented the written-consent workflow for donated hiker tracks.

## Plan steps 1.5 and 1.6 (complete, 2026-12-15)

- **1.5 Route groups against trail names (`repeats.py`, `alpha-dataset
  repeats`):** the fetch now keeps HikeAlong's `hikes.csv` beside the
  tracks (git-ignored) for the trail ids.
  [reports/hikealong_repeats.md](reports/hikealong_repeats.md) (131 eligible
  hikes on 5 named trails, neutral labels): ALPHA's `route_groups` never
  mixes trails (0 mixed groups, pair precision 100% at `min_share` 0.7 /
  0.8 / 0.9) but splits the main trail (126 hikes) into 15 / 25 / 44 groups
  (pair recall 15% / 8% / 4%). The log's distances on that trail range from
  8.4 to 15.4 km (5th-95th percentile; 20% within 5% of the median), so one
  trail name covers several loops and variants: the split is plausible and
  the trail names cannot show whether ALPHA's groups are too fine. Grouping
  131 hikes three times took about 28 minutes (`route_groups` compares every
  pair).
- **1.6 Generated hikes with known speeds (`recovery.py`, `alpha-dataset
  recovery`):** invented loop hikes walked at known DIN factors (ALPHA's own
  DIN time for the totals, log-normal noise sd 0.05, constant-slope climbs of
  3-15%) through the same screening and fits.
  [reports/synthetic_recovery.md](reports/synthetic_recovery.md): one
  factor recovered within 1.4% (truth inside the 95% interval in every run);
  flat factor within 6.4%, vertical factor within 12% (25% for a fast
  climber, whose climbing time is small next to the flat time); route
  grouping 12 / 12 in every run. Generator limits found on the way: points
  must be under 10 s apart for ALPHA's 20 s moving window, and independent
  sideways noise per point inflates distance (a smooth drift is used).
- **Privacy:** the owner's held-out set is `owner_heldout`; its reports go to
  `reports/local/` (git-ignored). `rasterio` is declared as a dependency
  (imported directly by `dem.py`).

## Experiment: Munter's rule & Campbell (2019) (complete, 2026-12-17)

- **Public log comparison (`experimental_methods.py`, `alpha-dataset
  experiment-methods`):** evaluated `munter` (Werner Munter, uphill 4 /
  downhill 6), `campbell_2019_10` (Campbell et al. 2019, 10th pct hiking pace),
  and `campbell_2019_50` (50th pct median) alongside ALPHA's 4 built-ins on
  `hikealong` (recorded + Copernicus DEM, gradient-stratified, and independent
  evaluation of the 19 tracks rejected by Tobler's >100% bin guard in ALPHA
  0.6.0) in
  [reports/hikealong_experiment_munter_campbell.md](reports/hikealong_experiment_munter_campbell.md):
  - On clean recorded tracks (n=106, 29 groups), `campbell_2019_10` has the
    lowest as-published bias (`+0.2% [-1.2%, +1.6%]`, LOO MedAE `4.6%`), while
    `munter` is worst on LOO MedAE (`6.8%` vs `4.4%--5.0%` for built-ins).
  - All 19 Tobler-rejected recorded tracks carried `ELEVATION_SPIKE_DETECTED`
    (median max-bin slope `731%`, max `1269%`). Total-ascent rules blew up
    (`+595%` to `+1418%`); Campbell's +/-30 deg clamp bounded error to `+88.6%`
    (still confirming that DEM replacement or spike exclusion is the real fix).
- **Steep alpine synthetic stress-test (`alpine_stress.py`, `alpha-dataset
  alpine-stress`):** evaluated 7 canonical alpine archetypes (0%--40% slopes)
  and an 18-route 3-truth cross-model LOO shape matrix in
  [reports/alpine_method_stress.md](reports/alpine_method_stress.md):
  - `campbell_2019_10` and DIN disagree strongly on steep climbs (`89 min`
    vs `230 min` for 4 km +1000 m). The disagreement is symmetric (`18.0%`
    LOO MedAE for Campbell against a DIN hiker, `17.3%` for DIN against a
    Campbell hiker), so the synthetic test cannot say which is right; DIN is
    `+39.0%` too slow on the clean recorded `hikealong` tracks. Real steep
    recordings (`owner_heldout`) decide.
- **Ranking on shared tracks (2026-12-17):** the "lowest validated error"
  line ranks methods on the tracks every method could estimate, so Tobler
  no longer wins on all recorded tracks by skipping the 19 spike tracks it
  refuses (now a five-way tie on 112 tracks). The DEM all-eligible line
  still ranks on each method's own tracks until the next run with the DEM
  tile cache.
  - `munter` tracks DIN/Swiss closely on steep terrain (`4.0%` LOO MedAE
    against DIN) but largely duplicates `swiss` without beating it on real
    hiking tracks.
