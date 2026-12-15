# Data-Quality Screening Report --- `hikealong`

Aggregate-only screening summary produced via `alpha.library`.
Contains no coordinates, track names, hike dates, or individual records.

## Provenance and software

- **Dataset:** HikeAlong log (`hikealong`)
- **Licence:** CC BY 4.0
- **Source:** https://hikealongtours.com/data/
- **Attribution:** HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.
- **Screened (UTC):** 2026-12-15T13:43:28Z
- **ALPHA version:** `0.5.0` (algorithm `0.3.0`)

## Screening counts

| Metric | Count | Share |
|---|---:|---:|
| Files seen | 131 | 100.0% |
| File read errors | 0 | 0.0% |
| Tracks seen | 131 | --- |
| Tracks missing timestamps | 0 | 0.0% |
| Tracks missing elevation | 0 | 0.0% |
| Eligible samples | 131 | 100.0% |

## Read errors by `ReadErrorCode`

_None._

## `sample_from_summary` rejections

_None._

## Quality warning frequencies

| Warning code | Count | % of tracks |
|---|---:|---:|
| `ELEVATION_SPIKE_DETECTED` | 16 | 12.2% |
| `GPS_JUMP_DETECTED` | 113 | 86.3% |
| `GRADIENT_OUTLIER` | 1 | 0.8% |
| `KIND_INFERRED` | 131 | 100.0% |
| `RECORDING_GAP` | 41 | 31.3% |

## Eligible sample distributions (aggregate)

| Metric | Min | P05 | IQR (P25 -- P75) | Median | P95 -- Max |
|---|---:|---:|---:|---:|---:|
| Distance (km) | 2.04 | 5.56 | 9.80 -- 12.98 | 11.37 | 14.60 -- 15.17 |
| Ascent (m) | 75.24 | 185.58 | 379.09 -- 563.77 | 455.93 | 679.42 -- 760.34 |
| Descent (m) | 75.38 | 223.03 | 370.61 -- 561.39 | 453.95 | 685.90 -- 760.34 |
| Moving time (min) | 36.57 | 67.56 | 130.02 -- 174.84 | 152.43 | 196.18 -- 208.63 |
