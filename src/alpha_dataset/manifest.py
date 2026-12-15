"""Dataset registry and pre-download licence/timestamp gate.

Mirrors DATASETS.md in code so benchmark pipelines refuse to process a
collection whose licence, rights, and timestamps have not been verified.
"""

from dataclasses import dataclass
from enum import StrEnum


class LicenceStatus(StrEnum):
    """Verification state of a candidate public dataset."""

    UNCHECKED = "unchecked"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True)
class DatasetEntry:
    """Metadata and gate status for a public hike collection."""

    dataset_id: str
    name: str
    purpose: str
    expected_licence: str
    attribution_required: bool
    source_url: str | None = None
    status: LicenceStatus = LicenceStatus.UNCHECKED
    timestamps_verified: bool = False
    licence_verified_date: str | None = None
    attribution_text: str | None = None
    notes: str = ""

    @property
    def is_ready(self) -> bool:
        """True only when licence, timestamps, and required attribution are verified."""
        if self.status is not LicenceStatus.APPROVED:
            return False
        if not self.timestamps_verified:
            return False
        return not (self.attribution_required and not self.attribution_text)


CANDIDATE_DATASETS: dict[str, DatasetEntry] = {
    "hikealong": DatasetEntry(
        dataset_id="hikealong",
        name="HikeAlong log",
        purpose=(
            "Personal-fit learning curves (ADR-016, ADR-017) and repeated trails "
            "(ADR-032, ADR-040); ~127 watch-recorded GPX tracks from one hiker."
        ),
        expected_licence="CC BY 4.0",
        attribution_required=True,
        source_url="https://hikealongtours.com/data/",
        status=LicenceStatus.APPROVED,
        timestamps_verified=True,
        licence_verified_date="2026-12-14",
        attribution_text=(
            "HikeAlong (2026). HikeAlong hiking log [data set]. "
            "https://hikealongtours.com/data/. Licensed CC BY 4.0."
        ),
        notes=(
            "Verified CC BY 4.0 on https://hikealongtours.com/data/. Watch-recorded "
            "GPX 1.1 tracks include lat/lon/ele and UTC timestamps; map-drawn "
            "post-walk routes carry no timestamps and are filtered during screening."
        ),
    ),
    "hikr_kaggle": DatasetEntry(
        dataset_id="hikr_kaggle",
        name="hikr.org collection on Kaggle",
        purpose=(
            "Cross-hiker comparison of published duration methods (ADR-046); "
            "~12,000 recorded mountain hikes by many hikers."
        ),
        expected_licence=(
            "Listed as CC0 on Kaggle (sourced from hikr.org; rights conflict)"
        ),
        attribution_required=False,
        source_url="https://www.kaggle.com/datasets/roccoli/gpx-hike-tracks",
        status=LicenceStatus.REJECTED,
        timestamps_verified=False,
        licence_verified_date="2026-12-14",
        notes=(
            "Rejected: hikr.org/disclaimer.php reserves all rights and states that "
            "copyright in user contributions remains with the individual users, "
            "contradicting the third-party CC0 claim on Kaggle."
        ),
    ),
    "osf_balearic": DatasetEntry(
        dataset_id="osf_balearic",
        name="OSF Balearic Islands Hiking GPS Trajectories",
        purpose=(
            "Cross-hiker comparison of published duration methods (ADR-046); "
            "~15,376 GPX tracks from ~2,965 users."
        ),
        expected_licence="None specified on OSF (third-party sport tracker source)",
        attribution_required=False,
        source_url="https://osf.io/77n9t/",
        status=LicenceStatus.REJECTED,
        timestamps_verified=False,
        licence_verified_date="2026-12-15",
        notes=(
            "Rejected: OSF node metadata reports node_license=None and tracks "
            "originated from an unnamed third-party sport tracker application."
        ),
    ),
    "osm_hiking": DatasetEntry(
        dataset_id="osm_hiking",
        name="OpenStreetMap Public GPS Traces (tag: hiking)",
        purpose=(
            "Cross-hiker comparison of published duration methods (ADR-046) "
            "across many independent hikers and terrains worldwide."
        ),
        expected_licence=(
            "Unclear (OSMF Contributor Terms cite ODbL/DbCL and CC BY-SA 2.0 "
            "for database contents; no clear primary statement for raw GPX traces)"
        ),
        attribution_required=True,
        source_url="https://www.openstreetmap.org/traces/tag/hiking",
        status=LicenceStatus.REJECTED,
        timestamps_verified=False,
        licence_verified_date="2026-12-15",
        attribution_text=None,
        notes=(
            "Rejected: no current unambiguous primary OSMF licence statement "
            "found for individual raw GPX trace downloads from /traces/<id>/data "
            "(conflicting historical ODbL vs CC BY-SA statements)."
        ),
    ),
    "owner_allgau": DatasetEntry(
        dataset_id="owner_allgau",
        name="Owner's Allgäu tours (local held-out set)",
        purpose=(
            "Held-out alpine evaluation of duration methods and DEM elevation "
            "on first-party tracks not used for tuning."
        ),
        expected_licence="First-party local held-out tracks (never committed)",
        attribution_required=False,
        source_url=None,
        status=LicenceStatus.APPROVED,
        timestamps_verified=True,
        licence_verified_date="2026-12-15",
        attribution_text=None,
        notes=(
            "Local-only first-party tracks placed in data/raw/owner_allgau/ "
            "(git-ignored). Reports contain aggregate statistics only."
        ),
    ),
}


def require_approved(dataset_id: str) -> DatasetEntry:
    """Return the dataset entry if approved and verified, otherwise raise ValueError."""
    if dataset_id not in CANDIDATE_DATASETS:
        known = ", ".join(sorted(CANDIDATE_DATASETS))
        raise ValueError(f"Unknown dataset {dataset_id!r}. Registered: {known}")
    entry = CANDIDATE_DATASETS[dataset_id]
    if not entry.is_ready:
        raise ValueError(
            f"Dataset {dataset_id!r} is not approved for processing "
            f"(status={entry.status.value}, "
            f"timestamps_verified={entry.timestamps_verified}, "
            f"attribution_set={bool(entry.attribution_text)}). "
            "Complete the pre-download checklist in DATASETS.md first."
        )
    return entry
