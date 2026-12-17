# Experimental Duration Methods (Munter & Campbell 2019) --- `hikealong`

Experiment-first evaluation of **Munter's rule** and **Campbell et al. (2019)** alongside ALPHA's four built-in methods (`din33466`, `naismith_langmuir`, `tobler`, `swiss`) via `alpha.library`.
Contains zero coordinates, track names, hike dates, or individual records.

## Provenance and candidate formulas

- **Dataset:** HikeAlong log (`hikealong`)
- **Licence:** CC BY 4.0
- **Source:** https://hikealongtours.com/data/
- **Attribution:** HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.
- **Evaluated (UTC):** 2026-12-17T10:26:06Z
- **ALPHA version:** `0.6.0` (algorithm `0.3.0`)
- **`munter`:** Werner Munter (*3x3 Lawinen*), applied per 50 m profile step: uphill/flat `(dx_km + dh_m / 100) / 4` h, downhill `(dx_km + |dh_m| / 100) / 6` h.
- **`campbell_2019_10`:** Campbell, Dennison, Butler & Page (2019), *Applied Geography* 106, Table 2, 10th percentile modified Lorentzian (hiking pace, 4.75 km/h flat, slope clamped to +/-30 deg).
- **`campbell_2019_50`:** Campbell et al. (2019), Table 2, 50th percentile modified Lorentzian (overall Strava foot-travel median, 9.19 km/h flat, slope clamped to +/-30 deg).

## Go / No-Go Verdict for ALPHA (`gpx_model`)

- **`munter` --- No-go (do not add to ALPHA):** On clean recorded `hikealong` tracks it has the worst route-grouped LOO MedAE of all 7 methods (`6.8%` vs `4.4%--5.0%` for ALPHA's built-ins). On steep alpine archetypes ([alpine_method_stress.md](alpine_method_stress.md)), it closely duplicates `swiss` (`4.0%` LOO MedAE vs DIN, identical uphill rate `4` = 15 min/km + 15 min/100 m) without offering a distinct advantage.
- **`campbell_2019_10` --- Hold (test on real steep recordings before promoting):** On rolling `hikealong` trails it has the lowest as-published bias (`+0.2% [-1.2%, +1.6%]` recorded, `+7.0%` DEM) and ties the best LOO MedAE (`4.5%--4.6%`), and its `+/-30 deg` clamp bounds error on the 19 Tobler-rejected spike tracks (`+88.6%` vs `+595%--1418%` for total-ascent rules). The open question is steep ground, where its curve and DIN's disagree strongly: `89 min` vs `230 min` for 4 km and +1000 m ([alpine_method_stress.md](alpine_method_stress.md)). The synthetic test cannot say which of the two is right: the disagreement is symmetric (Campbell scored against a DIN hiker `18.0%` LOO MedAE, DIN scored against a Campbell hiker `17.3%`), and DIN itself predicts `+39.0%` too slow on the clean recorded tracks here. Only real steep alpine recordings (`owner_heldout`) can decide.
- **`campbell_2019_50`:** Campbell et al. (2019), Table 2, 50th percentile modified Lorentzian (overall Strava foot-travel median, 9.19 km/h flat, slope clamped to +/-30 deg).

## Go / No-Go Verdict for ALPHA (`gpx_model`)

- **`munter` --- No-go (do not add to ALPHA):** On clean recorded `hikealong` tracks it has the worst route-grouped LOO MedAE of all 7 methods (`6.8%` vs `4.4%--5.0%` for ALPHA's built-ins). On steep alpine archetypes ([alpine_method_stress.md](alpine_method_stress.md)), it closely duplicates `swiss` (`4.0%` LOO MedAE vs DIN, identical uphill rate `4` = 15 min/km + 15 min/100 m) without offering a distinct advantage.
- **`campbell_2019_10` --- Hold (re-evaluate on real alpine tracks before promoting):** On rolling `hikealong` trails it has the lowest as-published bias (`+0.2% [-1.2%, +1.6%]` recorded, `+7.0%` DEM) and ties the best LOO MedAE (`4.5%--4.6%`), and its `+/-30 deg` clamp bounds error on the 19 Tobler-rejected spike tracks (`+88.6%` vs `+595%--1418%` for total-ascent rules). However, the steep alpine stress-test ([alpine_method_stress.md](alpine_method_stress.md)) shows it severely under-penalizes steep climbs (`89 min` for 4 km +1000 m vs `230 min` DIN; `18.0%` LOO MedAE / `73.3%` MaxAE against a DIN hiker across 2%--40% slopes). Do not promote until tested on real steep alpine recordings (`owner_heldout`).
- **`campbell_2019_50` --- No-go as a hiking preset:** As published it predicts 40%--47% too fast (Strava 50th percentile includes trail runners), even though its scaled shape (`4.6%--4.8%` LOO MedAE) matches the other methods on rolling terrain.
- **Elevation-spike finding:** All 19 recorded tracks rejected by ALPHA 0.6.0's `>100%` Tobler bin guard carried `ELEVATION_SPIKE_DETECTED` (median max-bin slope `731%`), confirming that DEM elevation replacement or spike exclusion --- not formula clamping --- is the right safeguard.

## recorded elevation --- all eligible (n = 131, groups = 29)

| Method | Source | n | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | 131 | +41.8% [+37.4%, +45.7%] | +34.4% -- +51.8% | 1.628x | 15.3% | 1183.8% |
| `naismith_langmuir` | ALPHA built-in | 131 | +6.3% [+4.2%, +10.0%] | +1.8% -- +14.9% | 1.191x | 12.8% | 669.3% |
| `tobler` | ALPHA built-in | 112 | -2.7% [-4.4%, -0.5%] | -6.5% -- +2.6% | 0.978x | 4.9% | 177.8% |
| `swiss` | ALPHA built-in | 131 | +52.7% [+46.7%, +57.9%] | +43.4% -- +64.4% | 1.692x | 12.8% | 797.7% |
| `munter` | experimental | 131 | +38.2% [+28.3%, +42.9%] | +26.2% -- +49.9% | 1.517x | 14.2% | 999.7% |
| `campbell_2019_10` | experimental | 131 | +1.6% [+0.1%, +3.8%] | -2.2% -- +9.5% | 1.062x | 6.9% | 169.5% |
| `campbell_2019_50` | experimental | 131 | -45.5% [-46.8%, -44.3%] | -48.0% -- -41.9% | 0.571x | 7.4% | 171.7% |

**Lowest validated error on the 112 tracks every method could estimate (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `campbell_2019_10`, `campbell_2019_50`

### Gradient-stratified as-published accuracy (median signed error / MAE)

| Avg climb gradient | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` | `munter` | `campbell_2019_10` | `campbell_2019_50` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| < 2% | 59 | +35.8% (MAE 35.8%) | +3.9% (MAE 4.9%) | -4.4% (MAE 6.2%) | +43.4% (MAE 43.4%) | +26.2% (MAE 26.2%) | +0.2% (MAE 5.1%) | -47.0% (MAE 47.2%) |
| 2 -- 5% | 52 | +43.8% (MAE 43.8%) | +6.3% (MAE 6.4%) | -1.3% (MAE 4.0%) | +56.0% (MAE 56.0%) | +41.3% (MAE 41.3%) | +0.8% (MAE 3.2%) | -45.6% (MAE 45.6%) |
| >= 5% | 20 | +1397.5% (MAE 1397.5%) | +584.8% (MAE 584.8%) | +14.7% (MAE 14.7%) | +1021.3% (MAE 1021.3%) | +1115.6% (MAE 1115.6%) | +88.5% (MAE 88.5%) | +24.4% (MAE 25.6%) |

### Tobler-rejected tracks (`>100%` slope bins, 19 of 131 recorded tracks)

ALPHA 0.6.0 refuses `tobler` on profiles containing 50 m bins steeper than 100%. Of these 19 tracks, 19 also carried `ELEVATION_SPIKE_DETECTED` (median max-bin slope `731%`, worst `1269%`). Non-failing methods evaluated independently on these tracks:

| Method | Source | n | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | 19 | +1418.0% [+1164.3%, +1590.6%] | +1124.7% -- +1578.0% | 14.766x | 16.9% | 79.4% |
| `naismith_langmuir` | ALPHA built-in | 19 | +594.6% [+487.0%, +667.7%] | +472.0% -- +660.9% | 6.789x | 16.0% | 74.4% |
| `swiss` | ALPHA built-in | 19 | +1037.7% [+859.6%, +1163.6%] | +834.0% -- +1152.2% | 11.134x | 16.2% | 75.0% |
| `munter` | experimental | 19 | +1132.9% [+935.1%, +1270.4%] | +905.6% -- +1259.2% | 12.045x | 16.5% | 76.7% |
| `campbell_2019_10` | experimental | 19 | +88.6% [+86.3%, +98.3%] | +82.0% -- +98.2% | 1.934x | 5.5% | 33.9% |
| `campbell_2019_50` | experimental | 19 | +24.5% [+22.7%, +31.0%] | +20.0% -- +31.0% | 1.276x | 5.3% | 38.6% |

## recorded elevation --- clean (excluding ELEVATION_SPIKE_DETECTED) (n = 106, groups = 29)

| Method | Source | n | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | 106 | +39.0% [+35.8%, +42.5%] | +33.3% -- +45.3% | 1.393x | 4.4% | 171.5% |
| `naismith_langmuir` | ALPHA built-in | 106 | +4.6% [+3.1%, +6.3%] | +0.5% -- +9.8% | 1.053x | 4.7% | 176.2% |
| `tobler` | ALPHA built-in | 106 | -3.3% [-4.7%, -1.4%] | -7.1% -- +1.8% | 0.976x | 4.6% | 178.4% |
| `swiss` | ALPHA built-in | 106 | +48.8% [+44.2%, +54.6%] | +41.3% -- +56.6% | 1.480x | 5.0% | 167.1% |
| `munter` | experimental | 106 | +33.2% [+26.7%, +39.8%] | +24.6% -- +41.5% | 1.309x | 6.8% | 165.1% |
| `campbell_2019_10` | experimental | 106 | +0.2% [-1.2%, +1.6%] | -3.7% -- +4.5% | 1.018x | 4.6% | 181.5% |
| `campbell_2019_50` | experimental | 106 | -46.6% [-47.3%, -45.5%] | -48.6% -- -43.8% | 0.539x | 4.6% | 178.2% |

**Lowest validated error on the 106 tracks every method could estimate (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `swiss`, `campbell_2019_10`, `campbell_2019_50`

### Gradient-stratified as-published accuracy (median signed error / MAE)

| Avg climb gradient | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` | `munter` | `campbell_2019_10` | `campbell_2019_50` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| < 2% | 59 | +35.8% (MAE 35.8%) | +3.9% (MAE 4.9%) | -4.4% (MAE 6.2%) | +43.4% (MAE 43.4%) | +26.2% (MAE 26.2%) | +0.2% (MAE 5.1%) | -47.0% (MAE 47.2%) |
| 2 -- 5% | 47 | +42.5% (MAE 42.5%) | +6.0% (MAE 6.3%) | -2.0% (MAE 3.9%) | +55.0% (MAE 55.0%) | +40.3% (MAE 40.3%) | +0.4% (MAE 3.1%) | -45.8% (MAE 45.8%) |

## dem elevation --- all eligible (n = 131, groups = 29)

| Method | Source | n | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | 131 | +62.5% [+59.1%, +65.8%] | +53.8% -- +70.9% | 1.654x | 5.1% | 156.3% |
| `naismith_langmuir` | ALPHA built-in | 131 | +17.6% [+15.6%, +19.9%] | +11.8% -- +23.8% | 1.195x | 5.3% | 172.7% |
| `tobler` | ALPHA built-in | 129 | +9.9% [+7.8%, +11.9%] | +4.3% -- +14.9% | 1.118x | 5.3% | 181.3% |
| `swiss` | ALPHA built-in | 131 | +82.7% [+78.6%, +86.3%] | +72.9% -- +93.2% | 1.844x | 5.6% | 150.3% |
| `munter` | experimental | 131 | +70.9% [+66.4%, +74.9%] | +62.5% -- +82.3% | 1.725x | 6.0% | 145.7% |
| `campbell_2019_10` | experimental | 131 | +7.2% [+6.0%, +8.6%] | +2.2% -- +12.0% | 1.096x | 5.2% | 176.0% |
| `campbell_2019_50` | experimental | 131 | -40.0% [-41.2%, -39.1%] | -43.2% -- -37.3% | 0.609x | 5.1% | 170.5% |

**Lowest validated error (within 1 percentage point; ranked on each method's own tracks, `tobler` on 129 of 131 --- to be rerun with the DEM tile cache to rank on the 129 tracks every method could estimate):** `din33466`, `naismith_langmuir`, `tobler`, `swiss`, `munter`, `campbell_2019_10`, `campbell_2019_50`

### Gradient-stratified as-published accuracy (median signed error / MAE)

| Avg climb gradient | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` | `munter` | `campbell_2019_10` | `campbell_2019_50` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| < 2% | 1 | +94.8% (MAE 94.8%) | +34.2% (MAE 34.2%) | +26.4% (MAE 26.4%) | +109.3% (MAE 109.3%) | +85.4% (MAE 85.4%) | +34.6% (MAE 34.6%) | -28.7% (MAE 28.7%) |
| 2 -- 5% | 126 | +62.0% (MAE 62.0%) | +17.5% (MAE 17.5%) | +9.7% (MAE 9.9%) | +82.0% (MAE 82.0%) | +70.4% (MAE 70.4%) | +7.0% (MAE 7.2%) | -40.1% (MAE 40.2%) |
| >= 5% | 4 | +81.4% (MAE 81.4%) | +27.4% (MAE 27.4%) | +19.6% (MAE 19.6%) | +101.8% (MAE 101.8%) | +92.8% (MAE 92.8%) | +13.1% (MAE 13.1%) | -35.5% (MAE 35.5%) |

### Tobler-rejected tracks (`>100%` slope bins, 2 of 131 dem tracks)

ALPHA 0.6.0 refuses `tobler` on profiles containing 50 m bins steeper than 100%. Of these 2 tracks, 2 also carried `ELEVATION_SPIKE_DETECTED` (median max-bin slope `117%`, worst `132%`). Non-failing methods evaluated independently on these tracks:

| Method | Source | n | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | 2 | +92.0% [+84.4%, +99.6%] | +88.2% -- +95.8% | n/a | n/a | n/a |
| `naismith_langmuir` | ALPHA built-in | 2 | +41.2% [+32.8%, +49.6%] | +37.0% -- +45.4% | n/a | n/a | n/a |
| `swiss` | ALPHA built-in | 2 | +116.5% [+107.1%, +125.9%] | +111.8% -- +121.2% | n/a | n/a | n/a |
| `munter` | experimental | 2 | +105.0% [+97.1%, +113.0%] | +101.0% -- +109.0% | n/a | n/a | n/a |
| `campbell_2019_10` | experimental | 2 | +25.9% [+21.3%, +30.5%] | +23.6% -- +28.2% | n/a | n/a | n/a |
| `campbell_2019_50` | experimental | 2 | -29.5% [-32.6%, -26.5%] | -31.1% -- -28.0% | n/a | n/a | n/a |

## dem elevation --- clean (excluding ELEVATION_SPIKE_DETECTED) (n = 115, groups = 27)

| Method | Source | n | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | 115 | +61.8% [+59.0%, +65.3%] | +53.6% -- +69.2% | 1.623x | 5.1% | 32.4% |
| `naismith_langmuir` | ALPHA built-in | 115 | +17.4% [+15.2%, +19.3%] | +11.4% -- +22.7% | 1.173x | 4.8% | 27.6% |
| `tobler` | ALPHA built-in | 115 | +9.8% [+7.2%, +11.9%] | +4.0% -- +13.7% | 1.100x | 4.6% | 28.2% |
| `swiss` | ALPHA built-in | 115 | +81.9% [+77.6%, +84.8%] | +72.3% -- +90.0% | 1.813x | 5.1% | 28.7% |
| `munter` | experimental | 115 | +70.3% [+65.5%, +74.0%] | +61.8% -- +79.1% | 1.702x | 5.2% | 32.0% |
| `campbell_2019_10` | experimental | 115 | +7.0% [+6.0%, +8.4%] | +1.8% -- +11.2% | 1.072x | 4.5% | 27.1% |
| `campbell_2019_50` | experimental | 115 | -40.2% [-41.3%, -39.3%] | -43.3% -- -38.0% | 0.597x | 4.8% | 26.7% |

**Lowest validated error on the 115 tracks every method could estimate (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `swiss`, `munter`, `campbell_2019_10`, `campbell_2019_50`

### Gradient-stratified as-published accuracy (median signed error / MAE)

| Avg climb gradient | n | `din33466` | `naismith_langmuir` | `tobler` | `swiss` | `munter` | `campbell_2019_10` | `campbell_2019_50` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 -- 5% | 112 | +61.5% (MAE 61.5%) | +17.2% (MAE 17.2%) | +9.5% (MAE 9.8%) | +81.4% (MAE 81.4%) | +70.1% (MAE 70.1%) | +6.8% (MAE 7.1%) | -40.3% (MAE 40.3%) |
| >= 5% | 3 | +80.4% (MAE 80.4%) | +27.0% (MAE 27.0%) | +18.6% (MAE 18.6%) | +101.0% (MAE 101.0%) | +92.2% (MAE 92.2%) | +12.8% (MAE 12.8%) | -35.6% (MAE 35.6%) |
