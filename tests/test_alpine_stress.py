"""Offline tests for the steep alpine synthetic stress-test."""

from pathlib import Path

from alpha_dataset.alpine_stress import (
    ALL_STRESS_METHODS,
    CROSS_MODEL_TRUTHS,
    canonical_alpine_archetypes,
    format_alpine_stress_markdown,
    format_alpine_stress_text,
    run_alpine_stress_test,
)
from alpha_dataset.cli import main


def test_alpine_stress_report_is_deterministic_and_complete() -> None:
    archetypes = canonical_alpine_archetypes()
    assert len(archetypes) == 7
    assert any(a.max_slope_pct >= 39.0 for a in archetypes)

    r1 = run_alpine_stress_test(
        seed=42, noise_sd=0.05, generated_at_utc="2026-12-17T11:00:00Z"
    )
    r2 = run_alpine_stress_test(
        seed=42, noise_sd=0.05, generated_at_utc="2026-12-17T11:00:00Z"
    )
    assert r1 == r2
    assert r1.n_suite_routes == 18
    assert len(r1.archetype_results) == 7
    assert len(r1.cross_model_cells) == len(CROSS_MODEL_TRUTHS) * len(
        ALL_STRESS_METHODS
    )

    # Diagonal self-recovery under 5% noise must stay close to the noise floor
    by_key = {(c.truth_method, c.method): c for c in r1.cross_model_cells}
    for truth in CROSS_MODEL_TRUTHS:
        assert by_key[(truth, truth)].loo_medae < 0.08

    text = format_alpine_stress_text(r1)
    assert "Very steep alpine ridge" in text
    assert "campbell_2019_10" in text

    md = format_alpine_stress_markdown(r1)
    assert "Steep Alpine Synthetic Stress-Test" in md
    assert "owner_heldout" in md


def test_cli_alpine_stress_writes_markdown(tmp_path: Path) -> None:
    out = tmp_path / "alpine_stress.md"
    rc = main(["alpine-stress", "--seed", "7", "--report-out", str(out)])
    assert rc == 0
    assert out.is_file()
    assert "Cross-model LOO shape matrix" in out.read_text(encoding="utf-8")
