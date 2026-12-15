"""Recovery of known speeds on generated hikes (plan step 1.6)."""

from pathlib import Path

import pytest

from alpha_dataset.cli import main
from alpha_dataset.recovery import (
    Truth,
    evaluate_recovery,
    format_recovery_markdown,
    generate_hikes,
    run_recovery,
)


def test_generation_is_deterministic_and_has_no_names() -> None:
    a = generate_hikes(Truth(1.0, 1.0), seed=3, n_routes=2, repeats=2)
    b = generate_hikes(Truth(1.0, 1.0), seed=3, n_routes=2, repeats=2)
    assert a == b and len(a) == 4
    assert all(b"synthetic" in raw for _, raw in a)


def test_one_factor_is_recovered() -> None:
    run = run_recovery(Truth(1.0, 1.0), seed=0, n_routes=6, repeats=2)
    assert run.groups_found == 6 and run.eligible == 12 and run.rejected == {}
    assert run.multiplier == pytest.approx(1.0, rel=0.03)
    assert run.multiplier_interval is not None
    lo, hi = run.multiplier_interval
    assert lo <= 1.0 <= hi


def test_flat_and_vertical_factors_are_recovered() -> None:
    run = run_recovery(Truth(1.2, 0.8, noise_sd=0.0), seed=1, n_routes=9, repeats=1)
    assert run.split_status == "fitted"
    assert run.horizontal_factor == pytest.approx(1.2, rel=0.03)
    assert run.vertical_factor == pytest.approx(0.8, rel=0.03)


def test_report_and_cli(tmp_path: Path) -> None:
    report = evaluate_recovery([Truth(1.0, 1.0)], seeds=(0,), n_routes=5, repeats=1)
    text = format_recovery_markdown(report)
    assert "| flat x1, vertical x1 | 5 / 5 |" in text
    assert "46.0" not in text and "10.0" not in text  # no coordinates
    out = tmp_path / "r.md"
    argv = ["recovery", "--seeds", "1", "--routes", "5", "--repeats", "1"]
    assert main([*argv, "--report-out", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("# Recovery of known speeds")
    assert main(["recovery", "--seeds", "0"]) == 2
