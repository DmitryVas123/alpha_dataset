"""Tests for Phase 5 independent FIT reader verification (ADR-041)."""

import gzip
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from alpha_dataset.cli import main
from alpha_dataset.fit_check import (
    SdkReferenceTrack,
    cross_check_fit_bytes,
    cross_check_fit_files,
    format_fit_check_markdown,
    format_fit_check_text,
    iter_fit_files,
)


def _build_synthetic_fit(*, with_pause: bool = True) -> bytes:
    """Encode a small synthetic FIT activity using optional ``garmin_fit_sdk``."""
    garmin_fit_sdk = pytest.importorskip("garmin_fit_sdk")
    enc = garmin_fit_sdk.Encoder()
    start = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
    enc.write_mesg(
        {
            "mesg_num": garmin_fit_sdk.Profile["mesg_num"]["FILE_ID"],
            "type": "activity",
            "manufacturer": "garmin",
            "product": 1,
            "time_created": start,
        }
    )
    for i in range(12):
        ts = start + timedelta(seconds=i * 10)
        if with_pause and i == 6:
            enc.write_mesg(
                {
                    "mesg_num": garmin_fit_sdk.Profile["mesg_num"]["EVENT"],
                    "timestamp": ts - timedelta(seconds=5),
                    "event": "timer",
                    "event_type": "stop_all",
                }
            )
            enc.write_mesg(
                {
                    "mesg_num": garmin_fit_sdk.Profile["mesg_num"]["EVENT"],
                    "timestamp": ts - timedelta(seconds=2),
                    "event": "timer",
                    "event_type": "start",
                }
            )
        enc.write_mesg(
            {
                "mesg_num": garmin_fit_sdk.Profile["mesg_num"]["RECORD"],
                "timestamp": ts,
                "position_lat": int((47.5 + i * 0.0001) * (1 << 31) / 180.0),
                "position_long": int(11.1 * (1 << 31) / 180.0),
                "enhanced_altitude": 850.0 + i * 1.5,
            }
        )
    return bytes(enc.close())


def test_cross_check_handles_sdk_and_alpha_errors_without_sdk() -> None:
    def failing_decoder(_raw: bytes) -> SdkReferenceTrack:
        raise ValueError("corrupt")

    sdk_err = cross_check_fit_bytes(b"bad", "bad.fit", sdk_decoder=failing_decoder)
    assert sdk_err.status == "sdk_error"
    assert sdk_err.error_code == "ValueError"

    def dummy_decoder(_raw: bytes) -> SdkReferenceTrack:
        return SdkReferenceTrack(
            lat_deg=np.array([47.5]),
            lon_deg=np.array([11.1]),
            ele_m=np.array([800.0]),
            time_utc_s=np.array([1700000000.0]),
            segment_count=1,
        )

    alpha_err = cross_check_fit_bytes(
        b"not a fit", "bad.fit", sdk_decoder=dummy_decoder
    )
    assert alpha_err.status == "alpha_error"
    assert alpha_err.error_code == "INVALID_FIT"


def test_cross_check_with_garmin_sdk_matches_synthetic_fit_and_pause() -> None:
    raw = _build_synthetic_fit(with_pause=True)
    outcome = cross_check_fit_bytes(raw, "synthetic.fit")
    assert outcome.status == "ok"
    assert outcome.alpha_points == 12
    assert outcome.sdk_points == 12
    assert outcome.alpha_segments == 2
    assert outcome.sdk_segments == 2
    assert outcome.max_lat_diff_deg is not None and outcome.max_lat_diff_deg < 1e-6
    assert outcome.max_lon_diff_deg is not None and outcome.max_lon_diff_deg < 1e-6
    assert outcome.max_ele_diff_m is not None and outcome.max_ele_diff_m < 0.5
    assert outcome.max_time_diff_s is not None and outcome.max_time_diff_s < 1.0


def test_cross_check_detects_tolerance_mismatch() -> None:
    raw = _build_synthetic_fit(with_pause=False)

    def shifted_decoder(_raw: bytes) -> SdkReferenceTrack:
        return SdkReferenceTrack(
            lat_deg=np.full(12, 47.9),
            lon_deg=np.full(12, 11.1),
            ele_m=np.full(12, 850.0),
            time_utc_s=np.full(12, 1700000000.0),
            segment_count=1,
        )

    outcome = cross_check_fit_bytes(raw, "synthetic.fit", sdk_decoder=shifted_decoder)
    assert outcome.status == "mismatch"
    assert "lat_exceeds_tolerance" in outcome.mismatch_reasons


def test_fit_check_batch_and_cli_on_fit_and_fit_gz(tmp_path: Path) -> None:
    raw = _build_synthetic_fit(with_pause=True)
    fit_dir = tmp_path / "fits"
    fit_dir.mkdir()
    (fit_dir / "secret_hike_1.fit").write_bytes(raw)
    (fit_dir / "secret_hike_2.fit.gz").write_bytes(gzip.compress(raw))

    summary = cross_check_fit_files(
        iter_fit_files(fit_dir), checked_at_utc="2026-12-15T10:00:00Z"
    )
    assert summary.files_seen == 2
    assert summary.ok_count == 2
    assert summary.mismatch_count == 0

    text = format_fit_check_text(summary)
    assert "Files checked: 2" in text
    assert "secret_hike" not in text

    md = format_fit_check_markdown(summary)
    assert "Independent FIT Reader Verification Report" in md
    assert "secret_hike" not in md
    assert "47.5" not in md

    report_out = tmp_path / "fit_report.md"
    assert main(["fit-check", str(fit_dir), "--report-out", str(report_out)]) == 0
    assert report_out.is_file()
    assert main(["fit-check", str(tmp_path / "missing")]) == 2
