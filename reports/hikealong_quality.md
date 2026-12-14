# Data-Quality Screening Report --- `hikealong`

Aggregate-only screening summary produced via `alpha.library`.
Contains no coordinates, track names, hike dates, or individual records.

## Provenance and software

- **Dataset:** HikeAlong log (`hikealong`)
- **Licence:** CC BY 4.0
- **Source:** https://hikealongtours.com/data/
- **Attribution:** HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.
- **Screened (UTC):** 2026-12-14T15:00:14Z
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
| `ELEVATION_SPIKE_DETECTED` | 25 | 19.1% |
| `GPS_JUMP_DETECTED` | 113 | 86.3% |
| `KIND_INFERRED` | 131 | 100.0% |
| `RECORDING_GAP` | 41 | 31.3% |

## Eligible sample distributions (aggregate)

| Metric | Min | P05 | IQR (P25 -- P75) | Median | P95 -- Max |
|---|---:|---:|---:|---:|---:|
| Distance (km) | 2.04 | 5.56 | 9.80 -- 12.98 | 11.37 | 14.60 -- 15.17 |
| Ascent (m) | 36.12 | 77.14 | 160.16 -- 369.28 | 244.18 | 7027.94 -- 8936.37 |
| Descent (m) | 46.48 | 90.24 | 165.65 -- 376.50 | 271.21 | 7032.50 -- 8948.39 |
| Moving time (min) | 37.50 | 67.39 | 129.90 -- 174.92 | 152.42 | 196.12 -- 208.75 |
