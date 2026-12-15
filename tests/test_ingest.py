"""Offline tests for dataset ingestion parsing and licence gating."""

from pathlib import Path

import pytest

from alpha_dataset.ingest import fetch_dataset, parse_hikealong_csv


def test_parse_hikealong_csv_extracts_and_deduplicates_gpx_urls() -> None:
    csv_text = (
        "date,trail,url\n"
        "2024-08-17,trail-a,https://hikealongtours.com/hikes/2024-08-17-trail-a/\n"
        "2024-08-17,trail-a,https://hikealongtours.com/hikes/2024-08-17-trail-a/\n"
        "2024-09-07,trail-b,https://hikealongtours.com/hikes/2024-09-07-trail-b/\n"
        "2024-09-14,trail-c,\n"
    )
    entries = parse_hikealong_csv(csv_text)
    assert entries == [
        (
            "2024-08-17-trail-a",
            "https://hikealongtours.com/hikes/2024-08-17-trail-a/track.gpx",
        ),
        (
            "2024-09-07-trail-b",
            "https://hikealongtours.com/hikes/2024-09-07-trail-b/track.gpx",
        ),
    ]


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://hikealongtours.com/hikes/2024-08-17-trail-a/",
        "https://evil.example/hikes/2024-08-17-trail-a/",
        "https://hikealongtours.com/other/2024-08-17-trail-a/",
        "https://hikealongtours.com/hikes/..%2Fsecret/",
    ],
)
def test_parse_hikealong_csv_rejects_unexpected_urls(bad_url: str) -> None:
    csv_text = f"date,url\n2024-08-17,{bad_url}\n"
    with pytest.raises(ValueError):
        parse_hikealong_csv(csv_text)


def test_fetch_dataset_blocks_rejected_and_unknown_without_network(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="not approved"):
        fetch_dataset("hikr_kaggle", tmp_path)
    with pytest.raises(ValueError, match="not approved"):
        fetch_dataset("osf_balearic", tmp_path)
    with pytest.raises(ValueError, match="not approved"):
        fetch_dataset("osm_hiking", tmp_path)
    with pytest.raises(ValueError, match="Unknown dataset"):
        fetch_dataset("unknown_dataset", tmp_path)


def test_fetch_keeps_the_trail_index_beside_the_tracks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from alpha_dataset import ingest

    csv_bytes = b"date,trail,url\n2024-01-01,loop,https://hikealongtours.com/hikes/2024-01-01/\n"

    def fake_get(url: str, *, timeout_s: float) -> bytes:  # no network in tests
        return csv_bytes if url == ingest.HIKEALONG_CSV_URL else b"<gpx/>"

    monkeypatch.setattr(ingest, "_http_get_bytes", fake_get)
    result = fetch_dataset("hikealong", tmp_path)
    assert result.downloaded == 1
    target = tmp_path / "hikealong"
    assert (target / ingest.HIKEALONG_INDEX_NAME).read_bytes() == csv_bytes
    assert (target / "2024-01-01.gpx").read_bytes() == b"<gpx/>"
