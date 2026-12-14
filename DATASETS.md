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

- **Status:** `unchecked`
- **Candidate recorded:** 2026-12-12
- **Purpose:** Single hiker with ~130 watch-recorded GPX tracks and repeated trails;
  evaluate how personal fits (`fit_speed_multiplier`, `fit_split_speeds`) improve
  with more routes (ADR-016, ADR-017) and check same-line / repeat-climb detection
  (ADR-032, ADR-040).
- **Expected format:** GPX with per-point timestamps.
- **Expected licence:** CC BY 4.0 (attribution required).
- **Pre-download checklist:**
  - [ ] Confirm canonical source URL and exact version/commit or release date.
  - [ ] Verify CC BY 4.0 licence text and author attribution string.
  - [ ] Confirm per-point timestamps and elevation data are present.
  - [ ] Confirm no restriction against local aggregate benchmarking.
- **Attribution (fill when approved):** _TBD_

---

## 2. `hikr_kaggle` --- hikr.org collection on Kaggle

- **Status:** `unchecked`
- **Candidate recorded:** 2026-12-12
- **Purpose:** ~12,000 recorded mountain hikes by many hikers; compare published
  duration methods (`din33466`, `naismith_langmuir`, `tobler`, `swiss`) across
  many people and terrain profiles (ADR-046).
- **Expected format:** GPX (timestamp presence and recording quality to be verified).
- **Expected licence:** Listed as CC0 on Kaggle, **but tracks were collected from
  hikr.org --- rights require explicit verification before download.**
- **Pre-download checklist:**
  - [ ] Check hikr.org terms of use and original track licensing vs Kaggle CC0 claim.
  - [ ] Decide `approved` or `rejected` based on verified rights (do not download if
    provenance/rights are unclear).
  - [ ] Verify whether GPX files include per-point timestamps (required for moving
    time and duration benchmarks) or only geometry.
  - [ ] Record dataset version, access date, and attribution/citation if approved.
- **Attribution (fill when approved):** _TBD_
