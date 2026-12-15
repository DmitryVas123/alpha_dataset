"""Tests for the dataset manifest and licence/timestamp gate."""

import pytest

from alpha_dataset.manifest import (
    CANDIDATE_DATASETS,
    DatasetEntry,
    LicenceStatus,
    require_approved,
)


def test_hikealong_is_approved_and_ready() -> None:
    entry = require_approved("hikealong")
    assert entry.status is LicenceStatus.APPROVED
    assert entry.timestamps_verified is True
    assert entry.licence_verified_date == "2026-12-14"
    assert entry.source_url == "https://hikealongtours.com/data/"
    assert entry.attribution_text is not None
    assert "CC BY 4.0" in entry.attribution_text
    assert entry.is_ready


def test_hikr_kaggle_is_rejected_and_blocked() -> None:
    entry = CANDIDATE_DATASETS["hikr_kaggle"]
    assert entry.status is LicenceStatus.REJECTED
    assert entry.licence_verified_date == "2026-12-14"
    assert not entry.is_ready
    with pytest.raises(ValueError, match="not approved"):
        require_approved("hikr_kaggle")


def test_osf_balearic_is_rejected_and_blocked() -> None:
    entry = CANDIDATE_DATASETS["osf_balearic"]
    assert entry.status is LicenceStatus.REJECTED
    assert entry.licence_verified_date == "2026-12-15"
    assert not entry.is_ready
    with pytest.raises(ValueError, match="not approved"):
        require_approved("osf_balearic")


def test_osm_hiking_is_rejected_and_blocked() -> None:
    entry = CANDIDATE_DATASETS["osm_hiking"]
    assert entry.status is LicenceStatus.REJECTED
    assert entry.licence_verified_date == "2026-12-15"
    assert not entry.is_ready
    with pytest.raises(ValueError, match="not approved"):
        require_approved("osm_hiking")


def test_owner_heldout_is_approved_local_heldout() -> None:
    entry = require_approved("owner_heldout")
    assert entry.status is LicenceStatus.APPROVED
    assert entry.timestamps_verified is True
    assert entry.attribution_required is False
    assert entry.is_ready


def test_unknown_dataset_raises() -> None:
    with pytest.raises(ValueError, match="Unknown dataset"):
        require_approved("nonexistent_collection")


def test_entry_is_ready_only_when_all_gates_pass() -> None:
    base = DatasetEntry(
        dataset_id="sample",
        name="Sample",
        purpose="Test",
        expected_licence="CC BY 4.0",
        attribution_required=True,
        status=LicenceStatus.APPROVED,
        timestamps_verified=True,
        licence_verified_date="2026-12-14",
        attribution_text="Author (2026), CC BY 4.0",
    )
    assert base.is_ready

    no_attribution = DatasetEntry(**{**base.__dict__, "attribution_text": None})
    assert not no_attribution.is_ready

    no_timestamps = DatasetEntry(**{**base.__dict__, "timestamps_verified": False})
    assert not no_timestamps.is_ready

    rejected = DatasetEntry(**{**base.__dict__, "status": LicenceStatus.REJECTED})
    assert not rejected.is_ready
