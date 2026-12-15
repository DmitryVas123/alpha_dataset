# Personal Fit Learning Curves & Repeated Routes --- `hikealong`

Aggregate-only evaluation of `alpha.library.route_groups` (ADR-032), `fit_speed_multiplier` (ADR-016), and `fit_split_speeds` (ADR-017).
Contains no coordinates, track names, hike dates, or individual records.

## Provenance and software

- **Dataset:** HikeAlong log (`hikealong`)
- **Licence:** CC BY 4.0
- **Source:** https://hikealongtours.com/data/
- **Attribution:** HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.
- **Evaluated (UTC):** 2026-12-15T08:38:04Z
- **ALPHA version:** `0.5.0` (algorithm `0.3.0`)
- **Subset:** clean (excluding ELEVATION_SPIKE_DETECTED)
- **Monte Carlo trials per $n$:** 50 (deterministic seed `42`, route-grouped train/test splits)

## Repeat-route structure (`alpha.library.route_groups`, default `min_share=0.8`)

| Metric | Value |
|---|---:|
| Activities in subset | 106 |
| Distinct route groups | 29 |
| Multi-repeat route groups | 17 |
| Singleton route groups | 12 |
| Largest group size | 18 |
| Median size of multi-repeat groups | 5.0 |

## Route-grouped vs ungrouped LOO validation

Compares leave-one-route-group-out validation (ADR-032) against naive per-track LOO where repeated walks of the same trail appear in both training and test sets.

| Model | Route-grouped LOO MedAE | Route-grouped MaxAE | Ungrouped LOO MedAE | Ungrouped MaxAE |
|---|---:|---:|---:|---:|
| `fit_speed_multiplier` | 4.4% (29 folds) | 171.5% | 4.4% (106 folds) | 170.9% |
| `fit_split_speeds` | 4.8% (29 folds) | 176.3% | 4.4% (106 folds) | 182.0% |

## Learning curve: `fit_speed_multiplier` (ADR-016, provisional 5-route gate)

| Training route groups ($n$) | Fit rate | OOS MedAE (median) | OOS MedAE IQR (P25 -- P75) | OOS MedAE P90 |
|---:|---:|---:|---:|---:|
| 3 | 100% (50/50) | 5.1% | 4.9% -- 6.6% | 7.8% |
| 5 | 100% (50/50) | 5.0% | 4.6% -- 5.9% | 7.3% |
| 8 | 100% (50/50) | 5.0% | 4.6% -- 5.7% | 7.2% |
| 12 | 100% (50/50) | 4.7% | 4.4% -- 5.3% | 6.3% |
| 16 | 100% (50/50) | 4.8% | 4.5% -- 5.2% | 6.0% |
| 20 | 100% (50/50) | 4.7% | 3.8% -- 5.3% | 5.9% |
| 24 | 100% (50/50) | 4.1% | 3.7% -- 4.9% | 6.3% |

## Learning curve: `fit_split_speeds` (ADR-017, provisional 8-route gate)

| Training route groups ($n$) | Fit rate | OOS MedAE (median) | OOS MedAE IQR (P25 -- P75) | OOS MedAE P90 |
|---:|---:|---:|---:|---:|
| 3 | 50% (25/50) | 5.4% | 4.8% -- 9.7% | 11.4% |
| 5 | 60% (30/50) | 5.2% | 4.3% -- 6.5% | 7.4% |
| 8 | 84% (42/50) | 4.9% | 4.4% -- 5.9% | 8.2% |
| 12 | 82% (41/50) | 4.6% | 4.4% -- 5.2% | 6.4% |
| 16 | 88% (44/50) | 4.5% | 4.1% -- 5.4% | 6.2% |
| 20 | 94% (47/50) | 4.7% | 4.0% -- 5.3% | 6.4% |
| 24 | 100% (50/50) | 4.3% | 3.8% -- 5.3% | 6.5% |

## Provisional threshold check: `moving_min_speed_m_s` (default `0.3 m/s`)

| `moving_min_speed_m_s` | Eligible | Clean | Median moving time (min) | Fitted DIN multiplier | Route-grouped LOO MedAE |
|---:|---:|---:|---:|---:|---:|
| 0.2 | 131 | 106 | 150.38 | 1.357x | 4.3% |
| 0.3 | 131 | 106 | 147.87 | 1.393x | 4.4% |
| 0.4 | 131 | 106 | 145.67 | 1.428x | 4.6% |
| 0.5 | 131 | 106 | 143.74 | 1.466x | 4.9% |

## Provisional threshold check: `RouteGroupParams.min_share` (default `0.8`)

| `min_share` | Distinct groups | Multi-repeat | Singletons | Max group size | Multiplier LOO MedAE | Split LOO MedAE |
|---:|---:|---:|---:|---:|---:|---:|
| 0.7 | 19 | 10 | 9 | 36 | 4.7% | 4.6% |
| 0.8 | 29 | 17 | 12 | 16 | 4.4% | 4.6% |
| 0.9 | 47 | 22 | 25 | 8 | 4.7% | 4.6% |
