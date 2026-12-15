# Duration Method Benchmark --- `hikealong`

Aggregate-only comparison of ALPHA's four published duration methods (`din33466`, `naismith_langmuir`, `tobler`, `swiss`) via `alpha.library`.
Contains no coordinates, track names, hike dates, or individual records.

## Provenance and software

- **Dataset:** HikeAlong log (`hikealong`)
- **Licence:** CC BY 4.0
- **Source:** https://hikealongtours.com/data/
- **Attribution:** HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.
- **Benchmarked (UTC):** 2026-12-15T13:40:13Z
- **ALPHA version:** `0.5.0` (algorithm `0.3.0`)
- **Validation grouping:** route-grouped (29 distinct route groups via `alpha.library.route_groups`)

## Overall results (all eligible, n = 131, groups = 29)

Relative error is defined as `method / recorded - 1` (positive means the published method predicts longer than recorded moving time). LOO MedAE / MaxAE are leave-one-group-out validation errors after fitting a single speed multiplier via `alpha.library.compare_methods`.

| Method | As-published median (95% bootstrap CI) | IQR (P25 -- P75) | P05 -- P95 | As-published MedAE | Fitted multiplier | LOO MedAE | LOO MaxAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| `din33466` | +41.8% [+37.4%, +45.7%] | +34.4% -- +51.8% | +24.1% -- +1477.2% | 41.8% | 1.628x | 15.3% | 1183.8% |
| `naismith_langmuir` | +6.3% [+4.2%, +10.0%] | +1.8% -- +14.9% | -4.8% -- +622.1% | 7.0% | 1.191x | 12.8% | 669.3% |
| `tobler` | -1.4% [-4.1%, +1.2%] | -6.1% -- +5.6% | -11.8% -- +549899865799.1% | 6.0% | 4.053x | 75.6% | 2960439244226689024.0% |
| `swiss` | +52.7% [+46.7%, +57.9%] | +43.4% -- +64.4% | +29.6% -- +1083.2% | 52.7% | 1.692x | 12.8% | 797.7% |

**Lowest validated error (within 1 percentage point):** `naismith_langmuir`, `swiss`

## Elevation-spike sensitivity (clean (excluding ELEVATION_SPIKE_DETECTED), n = 106, groups = 29)

Excluding the 25 tracks flagged with `ELEVATION_SPIKE_DETECTED` separates watch elevation-spike artefacts from clean hiking tracks:

| Method | As-published median (95% bootstrap CI) | IQR (P25 -- P75) | P05 -- P95 | As-published MedAE | Fitted multiplier | LOO MedAE | LOO MaxAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| `din33466` | +39.0% [+35.8%, +42.5%] | +33.3% -- +45.3% | +22.9% -- +60.1% | 39.0% | 1.393x | 4.4% | 171.5% |
| `naismith_langmuir` | +4.6% [+3.1%, +6.3%] | +0.5% -- +9.8% | -6.2% -- +20.0% | 5.4% | 1.053x | 4.7% | 176.2% |
| `tobler` | -3.3% [-4.7%, -1.4%] | -7.1% -- +1.8% | -12.0% -- +10.4% | 4.7% | 0.976x | 4.6% | 178.4% |
| `swiss` | +48.8% [+44.2%, +54.6%] | +41.3% -- +56.6% | +28.9% -- +72.9% | 48.8% | 1.480x | 5.0% | 167.1% |

**Lowest validated error on clean subset (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `swiss`

## Stratified as-published errors (clean (excluding ELEVATION_SPIKE_DETECTED))

Values show median signed relative error and median absolute error (MAE) per stratum.

### By distance

| Bucket | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` |
|---|---:|---:|---:|---:|---:|
| < 8 km | 9 | +37.1% (MAE 37.1%) | +6.5% (MAE 11.4%) | -1.5% (MAE 9.7%) | +48.2% (MAE 48.2%) |
| 8 -- 12 km | 53 | +35.4% (MAE 35.4%) | +2.9% (MAE 4.2%) | -5.8% (MAE 6.3%) | +44.0% (MAE 44.0%) |
| >= 12 km | 44 | +42.5% (MAE 42.5%) | +6.4% (MAE 6.6%) | -0.9% (MAE 3.0%) | +54.7% (MAE 54.7%) |

### By ascent

| Bucket | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` |
|---|---:|---:|---:|---:|---:|
| < 150 m | 25 | +31.3% (MAE 31.3%) | +0.4% (MAE 6.4%) | -7.6% (MAE 9.7%) | +37.3% (MAE 37.3%) |
| 150 -- 400 m | 80 | +39.6% (MAE 39.6%) | +4.9% (MAE 5.0%) | -2.7% (MAE 4.1%) | +51.0% (MAE 51.0%) |
| >= 400 m | 1 | +66.3% (MAE 66.3%) | +22.7% (MAE 22.7%) | +14.7% (MAE 14.7%) | +82.6% (MAE 82.6%) |

### By average climb gradient

| Bucket | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` |
|---|---:|---:|---:|---:|---:|
| < 2% | 59 | +35.8% (MAE 35.8%) | +3.9% (MAE 4.9%) | -4.4% (MAE 6.2%) | +43.4% (MAE 43.4%) |
| 2 -- 5% | 47 | +42.5% (MAE 42.5%) | +6.0% (MAE 6.3%) | -2.0% (MAE 3.9%) | +55.0% (MAE 55.0%) |

## Comparison with ALPHA ADR-046 baselines

Order of methods: `din33466` / `naismith_langmuir` / `tobler` / `swiss`.

| Dataset | Groups | As-published median | LOO validated MedAE |
|---|---:|---|---|
| Owner's activities (ADR-046) | 5 | +46% / +7% / +1% / +64% | 3% / 4% / 3% / 5% |
| Synthetic demo profile (ADR-046) | 14 | +56% / -4% / -10% / +58% | 10% / 12% / 10% / 10% |
| `hikealong` (all eligible) | 29 | +41.8% / +6.3% / -1.4% / +52.7% | 15.3% / 12.8% / 75.6% / 12.8% |
| `hikealong` (clean (excluding ELEVATION_SPIKE_DETECTED)) | 29 | +39.0% / +4.6% / -3.3% / +48.8% | 4.4% / 4.7% / 4.6% / 5.0% |
