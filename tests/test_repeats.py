"""Route groups against trail names (plan step 1.5): the comparison by hand."""

import pytest

from alpha_dataset.ingest import parse_hikealong_trails
from alpha_dataset.repeats import RepeatReport, compare_groups, format_repeats_markdown

CSV = (
    "date,trail,url\n"
    "2024-01-01,north-loop,https://hikealongtours.com/hikes/2024-01-01/\n"
    "2024-01-02,north-loop,https://hikealongtours.com/hikes/2024-01-02/\n"
    "2024-01-03,river,https://hikealongtours.com/hikes/2024-01-03/\n"
    "2024-01-04,,https://hikealongtours.com/hikes/2024-01-04/\n"
)


def test_trail_index_from_the_csv() -> None:
    assert parse_hikealong_trails(CSV) == {
        "2024-01-01": "north-loop",
        "2024-01-02": "north-loop",
        "2024-01-03": "river",
    }
    with pytest.raises(ValueError, match="trail"):
        parse_hikealong_trails("date,url\n")


def test_comparison_by_hand() -> None:
    # Trail x: hikes 1-4; trail y: hikes 5-6.
    # ALPHA's groups: {1, 2, 3}, {4, 5} (mixed), {6}.
    trails = {1: "x", 2: "x", 3: "x", 4: "x", 5: "y", 6: "y"}
    groups = {1: 10, 2: 10, 3: 10, 4: 20, 5: 20, 6: 30}
    c = compare_groups(groups, trails, 0.8)
    # Grouped pairs: (1,2) (1,3) (2,3) (4,5) -> 3 on the same trail of 4.
    # Same-trail pairs: 6 on x + 1 on y = 7 -> 3 grouped.
    assert c.pair_precision == pytest.approx(3 / 4)
    assert c.pair_recall == pytest.approx(3 / 7)
    assert (c.groups, c.mixed_groups) == (3, 1)
    a, b = c.trails
    assert (a.label, a.hikes, a.groups, a.largest_group_share) == (
        "Trail A",
        4,
        2,
        0.75,
    )
    assert (b.label, b.hikes, b.groups, b.largest_group_share) == ("Trail B", 2, 2, 0.5)


def test_report_uses_neutral_labels() -> None:
    c = compare_groups({1: 1, 2: 1}, {1: "north-loop", 2: "north-loop"}, 0.8)
    text = format_repeats_markdown(
        RepeatReport("0.5.0", "0.3.0", 2, 0, 1, (c,)), "Data attribution."
    )
    assert "north-loop" not in text and "Trail A" in text
    assert "| 0.8 | 1 | 0 | 100% | 100% |" in text
