# Duration Method Benchmark --- `hikealong`

Aggregate-only comparison of ALPHA's four published duration methods (`din33466`, `naismith_langmuir`, `tobler`, `swiss`) via `alpha.library`.
Contains no coordinates, track names, hike dates, or individual records.

## Provenance and software

- **Dataset:** HikeAlong log (`hikealong`)
- **Licence:** CC BY 4.0
- **Source:** https://hikealongtours.com/data/
- **Attribution:** HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.
- **Benchmarked (UTC):** 2026-12-15T13:43:29Z
- **ALPHA version:** `0.5.0` (algorithm `0.3.0`)
- **Validation grouping:** route-grouped (29 distinct route groups via `alpha.library.route_groups`)

## Overall results (all eligible, n = 131, groups = 29)

Relative error is defined as `method / recorded - 1` (positive means the published method predicts longer than recorded moving time). LOO MedAE / MaxAE are leave-one-group-out validation errors after fitting a single speed multiplier via `alpha.library.compare_methods`.

| Method | As-published median (95% bootstrap CI) | IQR (P25 -- P75) | P05 -- P95 | As-published MedAE | Fitted multiplier | LOO MedAE | LOO MaxAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| `din33466` | +62.5% [+59.1%, +65.8%] | +53.8% -- +70.9% | +44.0% -- +88.0% | 62.5% | 1.654x | 5.1% | 156.3% |
| `naismith_langmuir` | +17.6% [+15.6%, +19.9%] | +11.8% -- +23.8% | +5.4% -- +36.0% | 17.6% | 1.195x | 5.3% | 172.7% |
| `tobler` | +10.1% [+8.0%, +12.0%] | +4.3% -- +15.1% | -2.2% -- +27.8% | 10.1% | 1.124x | 5.1% | 179.9% |
| `swiss` | +82.7% [+78.6%, +86.3%] | +72.9% -- +93.2% | +60.0% -- +109.7% | 82.7% | 1.844x | 5.6% | 150.3% |

**Lowest validated error (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `swiss`

## Elevation-spike sensitivity (clean (excluding ELEVATION_SPIKE_DETECTED), n = 115, groups = 27)

Excluding the 16 tracks flagged with `ELEVATION_SPIKE_DETECTED` separates watch elevation-spike artefacts from clean hiking tracks:

| Method | As-published median (95% bootstrap CI) | IQR (P25 -- P75) | P05 -- P95 | As-published MedAE | Fitted multiplier | LOO MedAE | LOO MaxAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| `din33466` | +61.8% [+59.0%, +65.3%] | +53.6% -- +69.2% | +42.2% -- +84.3% | 61.8% | 1.623x | 5.1% | 32.4% |
| `naismith_langmuir` | +17.4% [+15.2%, +19.3%] | +11.4% -- +22.7% | +5.4% -- +34.9% | 17.4% | 1.173x | 4.8% | 27.6% |
| `tobler` | +9.8% [+7.2%, +11.9%] | +4.0% -- +13.7% | -2.9% -- +24.8% | 9.9% | 1.100x | 4.6% | 28.2% |
| `swiss` | +81.9% [+77.6%, +84.8%] | +72.3% -- +90.0% | +58.8% -- +106.6% | 81.9% | 1.813x | 5.1% | 28.7% |

**Lowest validated error on clean subset (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `swiss`

## Stratified as-published errors (clean (excluding ELEVATION_SPIKE_DETECTED))

Values show median signed relative error and median absolute error (MAE) per stratum.

### By distance

| Bucket | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` |
|---|---:|---:|---:|---:|---:|
| < 8 km | 9 | +48.5% (MAE 48.5%) | +6.3% (MAE 14.1%) | +3.5% (MAE 11.3%) | +62.4% (MAE 62.4%) |
| 8 -- 12 km | 58 | +59.6% (MAE 59.6%) | +15.5% (MAE 15.5%) | +7.2% (MAE 7.2%) | +78.6% (MAE 78.6%) |
| >= 12 km | 48 | +64.8% (MAE 64.8%) | +19.2% (MAE 19.2%) | +11.1% (MAE 11.1%) | +84.7% (MAE 84.7%) |

### By ascent

| Bucket | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` |
|---|---:|---:|---:|---:|---:|
| < 150 m | 4 | +39.2% (MAE 39.2%) | -1.7% (MAE 7.5%) | -6.8% (MAE 7.1%) | +54.6% (MAE 54.6%) |
| 150 -- 400 m | 36 | +56.7% (MAE 56.7%) | +14.9% (MAE 14.9%) | +5.7% (MAE 6.0%) | +73.2% (MAE 73.2%) |
| >= 400 m | 75 | +64.9% (MAE 64.9%) | +18.5% (MAE 18.5%) | +10.7% (MAE 10.7%) | +84.8% (MAE 84.8%) |

### By average climb gradient

| Bucket | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` |
|---|---:|---:|---:|---:|---:|
| 2 -- 5% | 112 | +61.5% (MAE 61.5%) | +17.2% (MAE 17.2%) | +9.5% (MAE 9.8%) | +81.4% (MAE 81.4%) |
| >= 5% | 3 | +80.4% (MAE 80.4%) | +27.0% (MAE 27.0%) | +18.6% (MAE 18.6%) | +101.0% (MAE 101.0%) |

## Comparison with ALPHA ADR-046 baselines

Order of methods: `din33466` / `naismith_langmuir` / `tobler` / `swiss`.

| Dataset | Groups | As-published median | LOO validated MedAE |
|---|---:|---|---|
| Owner's activities (ADR-046) | 5 | +46% / +7% / +1% / +64% | 3% / 4% / 3% / 5% |
| Synthetic demo profile (ADR-046) | 14 | +56% / -4% / -10% / +58% | 10% / 12% / 10% / 10% |
| `hikealong` (all eligible) | 29 | +62.5% / +17.6% / +10.1% / +82.7% | 5.1% / 5.3% / 5.1% / 5.6% |
| `hikealong` (clean (excluding ELEVATION_SPIKE_DETECTED)) | 27 | +61.8% / +17.4% / +9.8% / +81.9% | 5.1% / 4.8% / 4.6% / 5.1% |
