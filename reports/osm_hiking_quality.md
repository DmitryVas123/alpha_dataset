# Data-Quality Screening Report --- `osm_hiking`

Aggregate-only screening summary produced via `alpha.library`.
Contains no coordinates, track names, hike dates, or individual records.

## Provenance and software

- **Dataset:** OpenStreetMap Public GPS Traces (tag: hiking) (`osm_hiking`)
- **Licence:** ODbL 1.0
- **Source:** https://www.openstreetmap.org/traces/tag/hiking
- **Attribution:** © OpenStreetMap contributors. Public GPS Traces (tag: hiking), https://www.openstreetmap.org/traces/tag/hiking. Licensed ODbL 1.0 (https://www.openstreetmap.org/copyright).
- **Screened (UTC):** 2026-12-15T09:32:41Z
- **ALPHA version:** `0.5.0` (algorithm `0.3.0`)

## Screening counts

| Metric | Count | Share |
|---|---:|---:|
| Files seen | 200 | 100.0% |
| File read errors | 2 | 1.0% |
| Tracks seen | 288 | --- |
| Tracks missing timestamps | 0 | 0.0% |
| Tracks missing elevation | 1 | 0.3% |
| Eligible samples | 223 | 77.4% |

## Read errors by `ReadErrorCode`

| Code | Count |
|---|---:|
| `DECODE_ERROR` | 2 |

## `sample_from_summary` rejections

| Reason | Count |
|---|---:|
| ascent unknown (incomplete elevation) | 8 |
| moving time 0 min < 30 min | 14 |
| moving time 1 min < 30 min | 4 |
| moving time 10 min < 30 min | 1 |
| moving time 11 min < 30 min | 1 |
| moving time 12 min < 30 min | 2 |
| moving time 14 min < 30 min | 1 |
| moving time 16 min < 30 min | 1 |
| moving time 17 min < 30 min | 1 |
| moving time 18 min < 30 min | 1 |
| moving time 19 min < 30 min | 2 |
| moving time 2 min < 30 min | 2 |
| moving time 20 min < 30 min | 3 |
| moving time 22 min < 30 min | 1 |
| moving time 24 min < 30 min | 4 |
| moving time 26 min < 30 min | 4 |
| moving time 28 min < 30 min | 2 |
| moving time 29 min < 30 min | 1 |
| moving time 5 min < 30 min | 2 |
| moving time 6 min < 30 min | 3 |
| moving time 8 min < 30 min | 3 |
| moving time 9 min < 30 min | 2 |
| no timestamps, so no moving time | 2 |

## Quality warning frequencies

| Warning code | Count | % of tracks |
|---|---:|---:|
| `DUPLICATE_POINTS` | 4 | 1.4% |
| `ELEVATION_SPIKE_DETECTED` | 146 | 50.7% |
| `GPS_JUMP_DETECTED` | 170 | 59.0% |
| `GRADIENT_OUTLIER` | 15 | 5.2% |
| `KIND_INFERRED` | 285 | 99.0% |
| `MISSING_ELEVATION` | 12 | 4.2% |
| `MISSING_TIMESTAMPS` | 2 | 0.7% |
| `NON_MONOTONIC_TIME` | 9 | 3.1% |
| `RECORDING_GAP` | 166 | 57.6% |
| `SOURCE_SEGMENT_GAP` | 28 | 9.7% |

## Eligible sample distributions (aggregate)

| Metric | Min | P05 | IQR (P25 -- P75) | Median | P95 -- Max |
|---|---:|---:|---:|---:|---:|
| Distance (km) | 1.41 | 2.42 | 5.59 -- 21.11 | 10.50 | 291.24 -- 315.78 |
| Ascent (m) | 6.10 | 44.38 | 209.20 -- 1006.95 | 497.00 | 1725.28 -- 3707.40 |
| Descent (m) | 10.60 | 33.64 | 191.12 -- 1060.00 | 508.19 | 1725.70 -- 3732.20 |
| Moving time (min) | 30.67 | 37.89 | 59.83 -- 178.07 | 124.32 | 310.17 -- 641.08 |
