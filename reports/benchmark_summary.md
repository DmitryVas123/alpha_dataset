# ALPHA Public Hike Benchmark Summary --- `hikealong`

Reproducible, aggregate-only benchmark summary produced via `alpha.library` (ADR-045) for citation in ALPHA's documentation. Contains zero coordinates, zero track names, zero hike dates, and zero individual activity records.

## Provenance and software

- **ALPHA version:** `0.5.0` (algorithm `0.3.0`)
- **Dataset:** HikeAlong log (`hikealong`)
- **Licence:** CC BY 4.0
- **Source:** https://hikealongtours.com/data/
- **Attribution:** HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.
- **Screened (UTC):** 2026-12-15T08:12:56Z
- **Summary generated (UTC):** 2026-12-15T13:40:14Z

## Key takeaways for ALPHA

1. **Published method parity after personal scaling:** Across 106 tracks in 29 distinct route groups (clean (excluding ELEVATION_SPIKE_DETECTED)), as-published medians span +39.0% / +4.6% / -3.3% / +48.8% (`din33466` / `naismith_langmuir` / `tobler` / `swiss`), but route-grouped leave-one-out MedAE after fitting a single speed multiplier converges to 4.4% / 4.7% / 4.6% / 5.0%.
2. **Elevation-spike sensitivity:** 25 of 131 eligible watch tracks carried `ELEVATION_SPIKE_DETECTED`. Including them degrades DIN LOO MedAE to 15.3% and causes Tobler's exponential slope term to blow up (LOO MedAE 75.6%), supporting an explicit spike-exclusion gate for personal fits.
3. **Sample-size gates (ADR-016 / ADR-017):** On 29 route groups (17 repeated, max 18 repeats), `fit_speed_multiplier` fits 100% of splits from $n=3$ onward, while `fit_split_speeds` identifiability jumps sharply at ALPHA's provisional 8-route gate.

## 1. Screening and data quality

| Metric | Count |
|---|---:|
| Files seen | 131 |
| File read errors | 0 |
| Tracks seen | 131 |
| Missing timestamps | 0 |
| Missing elevation | 0 |
| Eligible samples | 131 |
| Distinct route groups (`route_groups`) | 29 |

## 2. Duration method accuracy vs ADR-046 baselines

Order: `din33466` / `naismith_langmuir` / `tobler` / `swiss`.

| Dataset | Route groups | As-published median | Route-grouped LOO MedAE |
|---|---:|---|---|
| Owner's activities (ADR-046) | 5 | +46% / +7% / +1% / +64% | 3% / 4% / 3% / 5% |
| Synthetic demo profile (ADR-046) | 14 | +56% / -4% / -10% / +58% | 10% / 12% / 10% / 10% |
| `hikealong` (all eligible, n=131) | 29 | +41.8% / +6.3% / -1.4% / +52.7% | 15.3% / 12.8% / 75.6% / 12.8% |
| `hikealong` (clean, n=106) | 29 | +39.0% / +4.6% / -3.3% / +48.8% | 4.4% / 4.7% / 4.6% / 5.0% |

### Detailed error ranges (clean (excluding ELEVATION_SPIKE_DETECTED))

95% confidence intervals are resampled by route group (1,000 cluster-bootstrap draws).

| Method | Published median (95% CI) | IQR (P25 -- P75) | P05 -- P95 | Fitted mult | LOO MedAE |
|---|---:|---:|---:|---:|---:|
| `din33466` | +39.0% [+35.8%, +42.5%] | +33.3% -- +45.3% | +22.9% -- +60.1% | 1.393x | 4.4% |
| `naismith_langmuir` | +4.6% [+3.1%, +6.3%] | +0.5% -- +9.8% | -6.2% -- +20.0% | 1.053x | 4.7% |
| `tobler` | -3.3% [-4.7%, -1.4%] | -7.1% -- +1.8% | -12.0% -- +10.4% | 0.976x | 4.6% |
| `swiss` | +48.8% [+44.2%, +54.6%] | +41.3% -- +56.6% | +28.9% -- +72.9% | 1.480x | 5.0% |

## 3. Personal-fit learning curves (route-grouped out-of-sample)

Evaluated over 50 deterministic route-grouped train/test splits per training route count $n$ (seed `42`).

| $n$ training routes | Multiplier fit rate | Multiplier OOS MedAE (P90) | Split-speed fit rate | Split-speed OOS MedAE (P90) |
|---:|---:|---:|---:|---:|
| 3 | 100% | 5.1% (7.8%) | 50% | 5.4% (11.4%) |
| 5 | 100% | 5.0% (7.3%) | 60% | 5.2% (7.4%) |
| 8 | 100% | 5.0% (7.2%) | 84% | 4.9% (8.2%) |
| 12 | 100% | 4.7% (6.3%) | 82% | 4.6% (6.4%) |
| 16 | 100% | 4.8% (6.0%) | 88% | 4.5% (6.2%) |
| 20 | 100% | 4.7% (5.9%) | 94% | 4.7% (6.4%) |
| 24 | 100% | 4.1% (6.3%) | 100% | 4.3% (6.5%) |
