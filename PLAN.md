# Plan --- ALPHA Dataset Project

Phased plan derived from `gpx_model/Project_Backlog.md` ("Dataset project" and
"A benchmark summary in ALPHA's docs") and `gpx_model/docs/adr/045-alpha-as-a-library.md`.

## Phase 0 --- Foundation (current)

- Repository layout, strict `.gitignore`, `pyproject.toml` pinned to `alpha-gpx>=0.5.0,<0.6.0`.
- Single import boundary (`alpha_dataset.alpha_api` -> `alpha.library`) enforced by
  `tests/test_architecture.py`.
- Dataset manifest and licence-approval gate (`manifest.py`, [DATASETS.md](DATASETS.md)).
- Pure screening pipeline (`screening.py`) that reads GPX/FIT bytes via `alpha.library`,
  analyses tracks, records rejection reasons without silent drops, and computes
  published method reference times without retaining coordinates.
- Synthetic end-to-end tests passing under `pytest`, `ruff`, and `mypy --strict`.

## Phase 1 --- Licence, rights, and timestamp verification

- Verify each candidate collection in [DATASETS.md](DATASETS.md) **before downloading**:
  - **HikeAlong log:** confirm CC BY 4.0 licence text, required attribution string,
    and per-point timestamps.
  - **hikr.org collection on Kaggle:** check provenance and rights (listed as CC0 on
    Kaggle, but sourced from hikr.org --- confirm whether redistribution/use is
    legally clear before downloading; reject if rights are unclear).
- Record decisions, dates, and exact attribution text in [DATASETS.md](DATASETS.md)
  and `manifest.py`.

## Phase 2 --- Ingestion, screening, and data-quality report

- Screen approved local collections in `data/raw/<dataset_id>/` into a local-only
  summary cache (`data/cache/`).
- Report aggregate screening counts: total files, read errors by `ReadErrorCode`,
  tracks missing timestamps/elevation, `sample_from_summary` rejections by reason,
  quality warning frequencies, and eligible sample counts.
- Verify memory and runtime performance on thousands of files (no database).

## Phase 3 --- Duration method benchmark across hikers

- Compare all four published methods (`din33466`, `naismith_langmuir`, `tobler`,
  `swiss`) via `alpha.library.method_inputs`, `method_reference_times`, and
  `compare_methods`.
- Measure:
  - As-published relative error (`method / recorded - 1`): median, IQR, 5th--95th
    percentiles, stratified by distance, ascent, and average gradient.
  - Per-hiker / per-collection error after fitting a single speed multiplier
    (route-grouped leave-one-out validation).
- Compare against ALPHA's existing findings (ADR-046: owner's 5 routes and
  14 synthetic routes).

## Phase 4 --- Personal fit learning curves and repeated routes

- On single-hiker collections with repeated trails (candidate: HikeAlong):
  - Group repeated routes with `alpha.library.route_groups` (ADR-032) and evaluate
    how route-grouped validation behaves on real repeats.
  - Learning curves for `fit_speed_multiplier` (ADR-016, 5-route gate) and
    `fit_split_speeds` (ADR-017, 8-route gate): out-of-sample error vs number of
    training routes $n = 3, 5, 8, 12, \dots$.
  - Check whether provisional thresholds (5/8-route gates, moving speed 0.3 m/s,
    same-line 0.8 overlap) hold on real watch data.

## Phase 5 --- Independent FIT reader verification (optional)

- Using the optional `fit-check` extra (`garmin-fit-sdk`, isolated in this repo per
  ADR-041), cross-check `alpha.library.read_file` on real FIT activity files
  (point counts, timestamps, lat/lon, elevation, timer pauses / source segments).
- Report any protocol gaps back to `gpx_model` as issues/tests.

## Phase 6 --- Aggregate benchmark summary for ALPHA docs

- Produce a reproducible Markdown/JSON aggregate summary in `reports/` with:
  - ALPHA version and `ALGORITHM_VERSION`;
  - dataset name, access date, licence, and attribution;
  - sample counts, screening exclusions, medians, and error ranges;
  - zero coordinates and zero individual track records.
- Ready to feed into ALPHA's backlog item *"A benchmark summary in ALPHA's docs"*.
