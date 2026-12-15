# ALPHA Public Hike Benchmark Summary --- `osm_hiking`

Reproducible, aggregate-only benchmark summary produced via `alpha.library` (ADR-045) for citation in ALPHA's documentation. Contains zero coordinates, zero track names, zero hike dates, and zero individual activity records.

## Provenance and software

- **ALPHA version:** `0.5.0` (algorithm `0.3.0`)
- **Dataset:** OpenStreetMap Public GPS Traces (tag: hiking) (`osm_hiking`)
- **Licence:** ODbL 1.0
- **Source:** https://www.openstreetmap.org/traces/tag/hiking
- **Attribution:** © OpenStreetMap contributors. Public GPS Traces (tag: hiking), https://www.openstreetmap.org/traces/tag/hiking. Licensed ODbL 1.0 (https://www.openstreetmap.org/copyright).
- **Screened (UTC):** 2026-12-15T09:32:41Z
- **Summary generated (UTC):** 2026-12-15T09:32:57Z

## Key takeaways for ALPHA

1. **Published method parity after personal scaling:** Across 91 tracks in 91 distinct route groups (clean (excluding ELEVATION_SPIKE_DETECTED)), as-published medians span +61.6% / +10.3% / +4.6% / +72.1% (`din33466` / `naismith_langmuir` / `tobler` / `swiss`), but route-grouped leave-one-out MedAE after fitting a single speed multiplier converges to 27.5% / 27.8% / 29.2% / 26.1%.
2. **Elevation-spike sensitivity:** 132 of 223 eligible watch tracks carried `ELEVATION_SPIKE_DETECTED`. Including them degrades DIN LOO MedAE to 48.2% and causes Tobler's exponential slope term to blow up (LOO MedAE 72.3%), supporting an explicit spike-exclusion gate for personal fits.
3. **Sample-size gates (ADR-016 / ADR-017):** On 91 route groups (0 repeated, max 1 repeats), `fit_speed_multiplier` fits 100% of splits from $n=3$ onward, while `fit_split_speeds` identifiability jumps sharply at ALPHA's provisional 8-route gate.

## 1. Screening and data quality

| Metric | Count |
|---|---:|
| Files seen | 200 |
| File read errors | 2 |
| Tracks seen | 288 |
| Missing timestamps | 0 |
| Missing elevation | 1 |
| Eligible samples | 223 |
| Distinct route groups (`route_groups`) | 91 |

## 2. Duration method accuracy vs ADR-046 baselines

Order: `din33466` / `naismith_langmuir` / `tobler` / `swiss`.

| Dataset | Route groups | As-published median | Route-grouped LOO MedAE |
|---|---:|---|---|
| Owner's activities (ADR-046) | 5 | +46% / +7% / +1% / +64% | 3% / 4% / 3% / 5% |
| Synthetic demo profile (ADR-046) | 14 | +56% / -4% / -10% / +58% | 10% / 12% / 10% / 10% |
| `osm_hiking` (all eligible, n=223) | 223 | +176.7% / +64.6% / +136.0% / +160.3% | 48.2% / 50.1% / 72.3% / 46.1% |
| `osm_hiking` (clean, n=91) | 91 | +61.6% / +10.3% / +4.6% / +72.1% | 27.5% / 27.8% / 29.2% / 26.1% |

### Detailed error ranges (clean (excluding ELEVATION_SPIKE_DETECTED))

| Method | Published median | IQR (P25 -- P75) | P05 -- P95 | Fitted mult | LOO MedAE |
|---|---:|---:|---:|---:|---:|
| `din33466` | +61.6% | +35.0% -- +107.5% | +8.3% -- +435.9% | 1.893x | 27.5% |
| `naismith_langmuir` | +10.3% | -8.1% -- +51.1% | -21.4% -- +286.4% | 1.319x | 27.8% |
| `tobler` | +4.6% | -13.8% -- +41.3% | -24.3% -- +285.5% | 1.272x | 29.2% |
| `swiss` | +72.1% | +42.9% -- +117.7% | +11.1% -- +448.1% | 1.990x | 26.1% |

## 3. Personal-fit learning curves (route-grouped out-of-sample)

Evaluated over 50 deterministic route-grouped train/test splits per training route count $n$ (seed `42`).

| $n$ training routes | Multiplier fit rate | Multiplier OOS MedAE (P90) | Split-speed fit rate | Split-speed OOS MedAE (P90) |
|---:|---:|---:|---:|---:|
| 3 | 100% | 25.8% (50.4%) | 56% | 24.8% (36.0%) |
| 5 | 100% | 23.4% (40.2%) | 76% | 25.0% (35.5%) |
| 8 | 100% | 26.9% (39.9%) | 82% | 25.4% (37.2%) |
| 12 | 100% | 26.2% (36.2%) | 76% | 24.3% (33.7%) |
| 16 | 100% | 28.0% (35.9%) | 86% | 27.0% (31.7%) |
| 20 | 100% | 28.0% (36.4%) | 88% | 26.5% (32.9%) |
| 24 | 100% | 26.3% (34.5%) | 84% | 26.1% (30.6%) |
