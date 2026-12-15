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

---

## 3. `osf_balearic` --- OSF Balearic Islands Hiking GPS Trajectories

- **Status:** `rejected`
- **Candidate recorded:** 2026-12-15
- **Verified:** 2026-12-15
- **Source checked:**
  - OSF repository: `https://osf.io/77n9t/` (`https://api.osf.io/v2/nodes/77n9t/`)
  - Associated paper: Lera et al. (2017), PLOS ONE (`PMC5443505`), 15,376 GPX files
    from ~2,965 users (2009--2016)
- **Purpose:** Large multi-hiker GPX collection for cross-hiker duration method
  benchmarking (ADR-046).
- **Rejection reason (missing licence / unclear third-party provenance):**
  - The OSF node API (`https://api.osf.io/v2/nodes/77n9t/`) returns
    `node_license: None` and `license: None` (no licence granted for reuse).
  - The paper describes the source as *"GPS traces from a sport social tracker
    application"*, without documented re-licensing permission from the original
    contributors or platform.
  - Per project rules, collections without an explicit open licence and clear
    provenance are **rejected** and must not be downloaded or processed.
- **Pre-download checklist:**
  - [x] Check OSF licence metadata and original track provenance (no licence
        attached; third-party sport tracker provenance).
  - [x] Decide `approved` or `rejected` based on verified rights (**`rejected`**).
- **Attribution:** _N/A (rejected)_

---

## 4. `osm_hiking` --- OpenStreetMap Public GPS Traces (`tag: hiking`)

- **Status:** `rejected`
- **Candidate recorded:** 2026-12-15
- **Verified:** 2026-12-15
- **Sources checked:**
  - Listing: `https://www.openstreetmap.org/traces/tag/hiking`
  - OSMF Contributor Terms: `https://osmfoundation.org/wiki/Licence/Contributor_Terms`
  - OSM Copyright & Legal FAQ: `https://www.openstreetmap.org/copyright`,
    `https://wiki.openstreetmap.org/wiki/Legal_FAQ`
  - Trace visibility page: `https://wiki.openstreetmap.org/wiki/Visibility_of_GPS_traces`
- **Purpose:** Multi-hiker worldwide GPX tracks uploaded by independent
  contributors; compare ALPHA's four published duration methods (`din33466`,
  `naismith_langmuir`, `tobler`, `swiss`) across many hikers and terrains
  (ADR-046).
- **Rejection reason (unclear licence for individual raw GPX trace downloads):**
  - `Visibility_of_GPS_traces` documents metadata/timestamp visibility only and
    makes no licence statement.
  - The OSMF Contributor Terms authorize OSMF to sub-license contributions *"as
    part of a database"* under ODbL 1.0 + DbCL 1.0 or CC BY-SA 2.0, while
    historical OSM statements on the public GPX trace archive conflict (e.g.,
    2010 ODbL proposal vs 2012 CC BY-SA statements vs raw-fact arguments).
  - No current, unambiguous primary OSMF legal statement was found confirming
    a single clear licence for individual raw GPX files downloaded from
    `/traces/<id>/data`.
  - Per project rules (applied consistently with `hikr_kaggle` and
    `osf_balearic`), collections with unclear or conflicting licence terms are
    **rejected** and must not be downloaded or reported on.
- **Pre-download checklist:**
  - [x] Check primary OSMF licence sources for raw GPX trace downloads
        (ambiguous/conflicting; no clear current primary statement found).
  - [x] Decide `approved` or `rejected` based on verified rights (**`rejected`**).
- **Attribution:** _N/A (rejected)_

---

## 5. `owner_heldout` --- Owner's Tours (Local Held-Out Set)

- **Status:** `approved` (local-only; never committed)
- **Registered:** 2026-12-15
- **Source:** Local user-recorded `.gpx` / `.fit` files placed in
  `data/raw/owner_heldout/` (git-ignored).
- **Purpose:** Held-out real-world test set (not tuned on during ALPHA's
  development) to evaluate duration methods and DEM elevation on alpine terrain.
- **Rights & licence:** First-party recordings owned by the repository author;
  no third-party redistribution. Raw tracks stay strictly local in `data/raw/`;
  its reports are written to `reports/local/` (git-ignored) and are not
  published. The dataset name and this entry name no place, hike, or date.
- **Usage:**
  ```bash
  # Place local .gpx / .fit files into data/raw/owner_heldout/ (git-ignored)
  alpha-dataset screen owner_heldout --group-routes
  alpha-dataset benchmark owner_heldout --report-out reports/local/owner_heldout_methods.md
  # Optional DEM comparison:
  alpha-dataset screen owner_heldout --elevation dem --group-routes --cache-dir data/cache/dem_run
  alpha-dataset benchmark owner_heldout --cache-dir data/cache/dem_run --report-out reports/local/owner_heldout_dem_methods.md
  ```
- **Attribution:** _First-party local held-out set (no external attribution required)._

---

## Consented Donor Tracks & Scouting Notes (2026-12-15)

### Adding donated hiker tracks (written consent)
To benchmark tracks donated by other hikers without committing any personal data:
1. Obtain written consent confirming permission to run local aggregate duration
   benchmarks and publish **aggregate-only** statistics (zero coordinates, dates,
   file names, or individual track records).
2. Add a `donated_<id>` entry to `manifest.py` and this file with consent date
   and status `approved`.
3. Place the raw `.gpx` / `.fit` files only in `data/raw/donated_<id>/`
   (git-ignored) and run `alpha-dataset screen` + `alpha-dataset benchmark`.

### Other public sources checked and ruled out for duration benchmarks
- **PCTA GPX Data (CC BY 4.0), Acadia National Park KML (Zenodo), Hong Kong
  Trails GPX (GitHub), Busan Trails GPX (GitHub):** geometry-only trail lines
  without per-point recording timestamps (cannot measure moving time).
- **viewmygpx.com sample GPX files (CC0):** explicitly synthetic routes rather
  than real recorded hikes.
