# Experimental Duration Methods (Munter & Campbell 2019) --- `hikealong`

Experiment-first evaluation of **Munter's rule** and **Campbell et al. (2019)** alongside ALPHA's four built-in methods (`din33466`, `naismith_langmuir`, `tobler`, `swiss`) via `alpha.library`.
Contains zero coordinates, track names, hike dates, or individual records.

## Provenance and candidate formulas

- **Dataset:** HikeAlong log (`hikealong`)
- **Licence:** CC BY 4.0
- **Source:** https://hikealongtours.com/data/
- **Attribution:** HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.
- **Evaluated (UTC):** 2026-12-17T10:03:52Z
- **ALPHA version:** `0.6.0` (algorithm `0.3.0`)
- **`munter`:** Werner Munter (*3x3 Lawinen*), applied per 50 m profile step: uphill/flat `(dx_km + dh_m / 100) / 4` h, downhill `(dx_km + |dh_m| / 100) / 6` h.
- **`campbell_2019_10`:** Campbell, Dennison, Butler & Page (2019), *Applied Geography* 106, Table 2, 10th percentile modified Lorentzian (hiking pace, 4.75 km/h flat, slope clamped to +/-30 deg).
- **`campbell_2019_50`:** Campbell et al. (2019), Table 2, 50th percentile modified Lorentzian (overall Strava foot-travel median, 9.19 km/h flat, slope clamped to +/-30 deg).

## recorded elevation --- all eligible (n = 112, groups = 25)

| Method | Source | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | +39.1% [+37.5%, +42.5%] | +33.7% -- +46.0% | 1.396x | 4.6% | 170.7% |
| `naismith_langmuir` | ALPHA built-in | +4.9% [+3.7%, +6.4%] | +0.9% -- +10.5% | 1.051x | 4.9% | 176.1% |
| `tobler` | ALPHA built-in | -2.7% [-4.1%, -1.4%] | -6.5% -- +2.6% | 0.974x | 4.9% | 178.5% |
| `swiss` | ALPHA built-in | +49.9% [+47.2%, +53.1%] | +41.5% -- +58.1% | 1.497x | 5.5% | 163.7% |
| `munter` | experimental | +33.8% [+30.5%, +38.4%] | +25.3% -- +42.8% | 1.337x | 6.7% | 159.1% |
| `campbell_2019_10` | experimental | +0.4% [-1.1%, +2.2%] | -3.3% -- +4.4% | 1.006x | 4.1% | 184.4% |
| `campbell_2019_50` | experimental | -46.4% [-47.0%, -45.5%] | -48.3% -- -43.5% | 0.538x | 4.7% | 178.6% |

**Lowest validated error (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `campbell_2019_10`, `campbell_2019_50`

## recorded elevation --- clean (excluding ELEVATION_SPIKE_DETECTED) (n = 106, groups = 25)

| Method | Source | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | +39.0% [+37.1%, +42.1%] | +33.3% -- +45.3% | 1.392x | 4.4% | 171.3% |
| `naismith_langmuir` | ALPHA built-in | +4.6% [+3.4%, +6.3%] | +0.5% -- +9.8% | 1.049x | 4.4% | 176.7% |
| `tobler` | ALPHA built-in | -3.3% [-4.4%, -1.4%] | -7.1% -- +1.8% | 0.972x | 4.5% | 179.1% |
| `swiss` | ALPHA built-in | +48.8% [+46.8%, +52.9%] | +41.3% -- +56.6% | 1.492x | 5.3% | 164.6% |
| `munter` | experimental | +33.2% [+28.8%, +36.9%] | +24.6% -- +41.5% | 1.332x | 6.4% | 160.3% |
| `campbell_2019_10` | experimental | +0.2% [-1.2%, +2.2%] | -3.7% -- +4.5% | 1.006x | 4.2% | 184.5% |
| `campbell_2019_50` | experimental | -46.6% [-47.1%, -45.5%] | -48.6% -- -43.8% | 0.537x | 4.6% | 178.9% |

**Lowest validated error (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `campbell_2019_10`, `campbell_2019_50`

## dem elevation --- all eligible (n = 129, groups = 29)

| Method | Source | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | +62.5% [+60.1%, +65.3%] | +53.7% -- +70.7% | 1.640x | 5.2% | 158.7% |
| `naismith_langmuir` | ALPHA built-in | +17.5% [+15.9%, +19.6%] | +11.8% -- +23.5% | 1.188x | 5.1% | 174.4% |
| `tobler` | ALPHA built-in | +9.9% [+8.3%, +11.8%] | +4.3% -- +14.9% | 1.108x | 5.4% | 184.0% |
| `swiss` | ALPHA built-in | +82.2% [+79.5%, +84.4%] | +72.7% -- +92.9% | 1.842x | 5.4% | 150.7% |
| `munter` | experimental | +70.8% [+67.9%, +73.7%] | +62.2% -- +81.8% | 1.730x | 5.7% | 145.2% |
| `campbell_2019_10` | experimental | +7.1% [+6.2%, +8.4%] | +2.2% -- +11.8% | 1.079x | 4.7% | 180.5% |
| `campbell_2019_50` | experimental | -40.0% [-40.9%, -39.3%] | -43.2% -- -37.3% | 0.603x | 5.0% | 173.2% |

**Lowest validated error (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `swiss`, `campbell_2019_10`, `campbell_2019_50`

## dem elevation --- clean (excluding ELEVATION_SPIKE_DETECTED) (n = 115, groups = 27)

| Method | Source | As-published median (95% CI) | IQR (P25 -- P75) | Fitted mult | LOO MedAE | LOO MaxAE |
|---|---|---:|---:|---:|---:|---:|
| `din33466` | ALPHA built-in | +61.8% [+59.1%, +64.0%] | +53.6% -- +69.2% | 1.618x | 5.1% | 31.7% |
| `naismith_langmuir` | ALPHA built-in | +17.4% [+15.1%, +18.5%] | +11.4% -- +22.7% | 1.171x | 5.0% | 26.6% |
| `tobler` | ALPHA built-in | +9.8% [+7.4%, +10.8%] | +4.0% -- +13.7% | 1.092x | 4.7% | 28.3% |
| `swiss` | ALPHA built-in | +81.9% [+78.6%, +84.1%] | +72.3% -- +90.0% | 1.818x | 5.1% | 27.4% |
| `munter` | experimental | +70.3% [+66.8%, +73.4%] | +61.8% -- +79.1% | 1.708x | 5.2% | 30.5% |
| `campbell_2019_10` | experimental | +7.0% [+5.9%, +7.7%] | +1.8% -- +11.2% | 1.064x | 4.4% | 26.1% |
| `campbell_2019_50` | experimental | -40.2% [-41.2%, -39.6%] | -43.3% -- -38.0% | 0.595x | 4.6% | 25.9% |

**Lowest validated error (within 1 percentage point):** `din33466`, `naismith_langmuir`, `tobler`, `swiss`, `munter`, `campbell_2019_10`, `campbell_2019_50`
