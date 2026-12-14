"""Tests for the dataset manifest and licence/timestamp gate."""

import pytest

from alpha_dataset.manifest import (
    CANDIDATE_DATASETS,
    DatasetEntry,
    LicenceStatus,
    require_approved,
)


def test_all_initial_candidates_are_blocked_until_verified() -> None:
    assert "hikealong" in CANDIDATE_DATASETS
    assert "hikr_kaggle" in CANDIDATE_DATASETS
    for dataset_id, entry in CANDIDATE_DATASETS.items():
        assert not entry.is_ready
        with pytest.raises(ValueError, match="not approved"):
            require_approved(dataset_id)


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
