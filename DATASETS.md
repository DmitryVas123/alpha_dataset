# Candidate Datasets

Every collection must pass the **licence, rights, and timestamp check** below
before any download or benchmark run. Status starts at `unchecked` and moves to
`approved` or `rejected` with date and evidence.

Rule (from `gpx_model/Project_Backlog.md` and ADR-045):
- Downloaded files go only in `data/raw/<id>/` (git-ignored).
- Never commit raw tracks, coordinates, or individual hike metadata.
- Every published aggregate report must name the dataset, version/date, and licence
  (with attribution where required).

---

## 1. `hikealong` --- HikeAlong log

- **Status:** `approved`
- **Candidate recorded:** 2026-12-12
- **Verified:** 2026-12-14
- **Canonical source:** `https://hikealongtours.com/data/`
  - Hike index CSV: `https://hikealongtours.com/data/hikes.csv`
  - Per-hike GPX files: `https://hikealongtours.com/hikes/<id>/track.gpx`
- **Purpose:** Single hiker with ~127 watch-recorded GPX tracks and repeated trails;
  evaluate how personal fits (`fit_speed_multiplier`, `fit_split_speeds`) improve
  with more routes (ADR-016, ADR-017) and check same-line / repeat-climb detection
  (ADR-032, ADR-040).
- **Verified format:** GPX 1.1 as exported by the watch, containing latitude,
  longitude, elevation, and UTC timestamp for every point. Note: post-walk
  map-drawn routes are served under the same path without timestamps and will be
  cleanly rejected and counted by the screening pipeline.
- **Verified licence:** Creative Commons Attribution 4.0 International (CC BY 4.0).
  The data page explicitly states: *"The CSV, the JSON files and the GPX files are
  licensed under Creative Commons Attribution 4.0 International (CC BY 4.0). Copy
  them, chart them, publish work built on them, commercially or not; the one
  condition is credit."* (Weather columns in the CSV come from Open-Meteo, also
  CC BY 4.0; not used by ALPHA GPX benchmarks.)
- **Pre-download checklist:**
  - [x] Confirm canonical source URL and exact version/commit or release date
        (`https://hikealongtours.com/data/`; rolling log, verified 2026-12-14;
        record exact snapshot date / latest hike date at download time).
  - [x] Verify CC BY 4.0 licence text and author attribution string.
  - [x] Confirm per-point timestamps and elevation data are present (watch-recorded
        GPX 1.1 files have `lat`, `lon`, `ele`, and UTC `time`; map-drawn routes
        without timestamps are excluded during screening).
  - [x] Confirm no restriction against local aggregate benchmarking.
- **Attribution:**
  > HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.

---

## 2. `hikr_kaggle` --- hikr.org collection on Kaggle

- **Status:** `rejected`
- **Candidate recorded:** 2026-12-12
- **Verified:** 2026-12-14
- **Source checked:**
  - Kaggle listing: `https://www.kaggle.com/datasets/roccoli/gpx-hike-tracks`
    (uploaded 2018-06-17, tagged `CC0: Public Domain`, ~12,141 hikes)
  - Original source terms: `https://www.hikr.org/disclaimer.php` and
    `https://www.hikr.org/about-us.php`
- **Purpose:** ~12,000 recorded mountain hikes by many hikers; compare published
  duration methods (`din33466`, `naismith_langmuir`, `tobler`, `swiss`) across
  many people and terrain profiles (ADR-046).
- **Rejection reason (rights / provenance conflict):**
  - Although the third-party Kaggle upload lists `CC0: Public Domain`, the tracks
    originate from `hikr.org`.
  - `hikr.org` footer states `© 2003-2026 hikr.org und die Autoren`, and
    `https://www.hikr.org/disclaimer.php` states: *"Die Website 'hikr.org', das
    Programm und das Layout gehören zu Anna Putrino und Stanislav Chachkov. Alle
    Rechte vorbehalten. Die Urheberrechte an Texten, Bildern und anderen Beiträgen
    von Nutzern der Website 'hikr.org' bleiben bei ebendiesen Nutzern."* (All
    rights reserved; copyright in user contributions remains with the individual
    users.)
  - No CC0 dedication, open licence, or documented permission from hikr.org or
    its contributors to re-license the GPX tracks as CC0 could be verified.
  - Per project rules, collections with unclear provenance/rights are **rejected**
    and must not be downloaded or processed.
- **Pre-download checklist:**
  - [x] Check hikr.org terms of use and original track licensing vs Kaggle CC0 claim
        (conflict found: hikr.org reserves all rights and retains user copyright).
  - [x] Decide `approved` or `rejected` based on verified rights (**`rejected`**).
  - [ ] Verify whether GPX files include per-point timestamps (skipped --- rejected
        on rights grounds before download).
  - [ ] Record dataset version, access date, and attribution/citation (not applicable).
- **Attribution:** _N/A (rejected)_
