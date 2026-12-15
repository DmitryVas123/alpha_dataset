# Duration Method Benchmark --- `osm_hiking`

Aggregate-only comparison of ALPHA's four published duration methods (`din33466`, `naismith_langmuir`, `tobler`, `swiss`) via `alpha.library`.
Contains no coordinates, track names, hike dates, or individual records.

## Provenance and software

- **Dataset:** OpenStreetMap Public GPS Traces (tag: hiking) (`osm_hiking`)
- **Licence:** ODbL 1.0
- **Source:** https://www.openstreetmap.org/traces/tag/hiking
- **Attribution:** © OpenStreetMap contributors. Public GPS Traces (tag: hiking), https://www.openstreetmap.org/traces/tag/hiking. Licensed ODbL 1.0 (https://www.openstreetmap.org/copyright).
- **Benchmarked (UTC):** 2026-12-15T09:32:42Z
- **ALPHA version:** `0.5.0` (algorithm `0.3.0`)
- **Validation grouping:** per-track ungrouped (223 groups; run `screen --group-routes` for repeat-route grouping)

## Overall results (all eligible, n = 223, groups = 223)

Relative error is defined as `method / recorded - 1` (positive means the published method predicts longer than recorded moving time). LOO MedAE / MaxAE are leave-one-group-out validation errors after fitting a single speed multiplier via `alpha.library.compare_methods`.

| Method | As-published median | As-published IQR (P25 -- P75) | As-published P05 -- P95 | As-published MedAE | Fitted multiplier | LOO MedAE | LOO MaxAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| `din33466` | +176.7% | +64.4% -- +348.3% | +21.0% -- +2830.0% | 176.7% | 3.253x | 48.2% | 918.4% |
| `naismith_langmuir` | +64.6% | +10.3% -- +216.9% | -16.0% -- +2222.2% | 64.6% | 2.226x | 50.1% | 1080.1% |
| `tobler` | +136.0% | +4.6% -- +411.7% | -19.1% -- +2390.8% | 136.0% | 3.805x | 72.3% | 2372604507420.4% |
| `swiss` | +160.3% | +73.9% -- +340.0% | +29.7% -- +2880.1% | 160.3% | 3.293x | 46.1% | 923.9% |

**Lowest validated error (within 1 percentage point):** `swiss`

## Elevation-spike sensitivity (clean (excluding ELEVATION_SPIKE_DETECTED), n = 91, groups = 91)

Excluding the 132 tracks flagged with `ELEVATION_SPIKE_DETECTED` separates watch elevation-spike artefacts from clean hiking tracks:

| Method | As-published median | As-published IQR (P25 -- P75) | As-published P05 -- P95 | As-published MedAE | Fitted multiplier | LOO MedAE | LOO MaxAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| `din33466` | +61.6% | +35.0% -- +107.5% | +8.3% -- +435.9% | 61.6% | 1.893x | 27.5% | 1566.7% |
| `naismith_langmuir` | +10.3% | -8.1% -- +51.1% | -21.4% -- +286.4% | 19.9% | 1.319x | 27.8% | 1805.6% |
| `tobler` | +4.6% | -13.8% -- +41.3% | -24.3% -- +285.5% | 18.4% | 1.272x | 29.2% | 1812.7% |
| `swiss` | +72.1% | +42.9% -- +117.7% | +11.1% -- +448.1% | 72.1% | 1.990x | 26.1% | 1506.3% |

**Lowest validated error on clean subset (within 1 percentage point):** `swiss`

## Stratified as-published errors (clean (excluding ELEVATION_SPIKE_DETECTED))

Values show median signed relative error and median absolute error (MAE) per stratum.

### By distance

| Bucket | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` |
|---|---:|---:|---:|---:|---:|
| < 8 km | 46 | +59.3% (MAE 59.3%) | +10.5% (MAE 17.8%) | +4.0% (MAE 16.0%) | +74.3% (MAE 74.3%) |
| 8 -- 12 km | 12 | +40.1% (MAE 40.1%) | +2.5% (MAE 18.7%) | -5.3% (MAE 18.4%) | +51.3% (MAE 51.3%) |
| >= 12 km | 33 | +67.1% (MAE 67.1%) | +13.9% (MAE 20.5%) | +7.4% (MAE 18.8%) | +75.8% (MAE 75.8%) |

### By ascent

| Bucket | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` |
|---|---:|---:|---:|---:|---:|
| < 150 m | 28 | +57.1% (MAE 57.1%) | +6.0% (MAE 17.7%) | +1.5% (MAE 17.9%) | +70.1% (MAE 70.1%) |
| 150 -- 400 m | 28 | +71.4% (MAE 71.4%) | +21.2% (MAE 21.7%) | +8.2% (MAE 18.6%) | +80.9% (MAE 80.9%) |
| >= 400 m | 35 | +61.6% (MAE 61.6%) | +9.1% (MAE 19.9%) | +3.7% (MAE 16.3%) | +65.9% (MAE 65.9%) |

### By average climb gradient

| Bucket | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` |
|---|---:|---:|---:|---:|---:|
| < 2% | 25 | +105.1% (MAE 105.1%) | +58.0% (MAE 58.0%) | +45.3% (MAE 45.3%) | +116.2% (MAE 116.2%) |
| 2 -- 5% | 30 | +44.3% (MAE 44.3%) | +4.1% (MAE 13.0%) | -3.7% (MAE 16.0%) | +60.7% (MAE 60.7%) |
| >= 5% | 36 | +69.5% (MAE 69.5%) | +11.0% (MAE 19.9%) | +3.5% (MAE 15.4%) | +73.9% (MAE 73.9%) |

## Comparison with ALPHA ADR-046 baselines

Order of methods: `din33466` / `naismith_langmuir` / `tobler` / `swiss`.

| Dataset | Groups | As-published median | LOO validated MedAE |
|---|---:|---|---|
| Owner's activities (ADR-046) | 5 | +46% / +7% / +1% / +64% | 3% / 4% / 3% / 5% |
| Synthetic demo profile (ADR-046) | 14 | +56% / -4% / -10% / +58% | 10% / 12% / 10% / 10% |
| `osm_hiking` (all eligible) | 223 | +176.7% / +64.6% / +136.0% / +160.3% | 48.2% / 50.1% / 72.3% / 46.1% |
| `osm_hiking` (clean (excluding ELEVATION_SPIKE_DETECTED)) | 91 | +61.6% / +10.3% / +4.6% / +72.1% | 27.5% / 27.8% / 29.2% / 26.1% |
