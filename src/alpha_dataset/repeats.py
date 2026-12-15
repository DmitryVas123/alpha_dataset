"""Route groups against the log's own trail names (plan step 1.5).

ALPHA groups activities that follow each other's line (``route_groups``,
ADR-032); the personal fits validate by those groups. The HikeAlong log
names the trail of every hike, which gives an independent answer to "same
route?". This module groups the eligible hikes (the same eligibility as
the benchmark) at several ``min_share`` values and compares:

-   **pairs:** of the pairs ALPHA put in one group, the share on the same
    trail (precision); of the pairs on the same trail, the share ALPHA put
    in one group (recall);
-   **per trail:** how many groups its hikes fell into;
-   **mixed groups:** groups with hikes of more than one trail.

A trail name is not a line: one trail can be walked as different loops or
out-and-backs, so a trail split into several groups is not by itself an
error. Trails appear in reports as neutral labels (Trail A, B, ...), by
number of hikes.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations

from alpha_dataset.alpha_api import alpha

DEFAULT_MIN_SHARES = (0.7, 0.8, 0.9)


@dataclass(frozen=True)
class TrailSplit:
    label: str  # neutral: Trail A, B, ... by number of hikes
    hikes: int
    groups: int
    largest_group_share: float  # of the trail's hikes in its largest group


@dataclass(frozen=True)
class GroupingCheck:
    min_share: float
    groups: int
    mixed_groups: int
    pair_precision: float | None
    pair_recall: float | None
    trails: tuple[TrailSplit, ...]


@dataclass(frozen=True)
class RepeatReport:
    alpha_version: str
    algorithm_version: str
    hikes: int
    hikes_without_trail: int
    trails: int
    checks: tuple[GroupingCheck, ...]


def _pairs(groups: Mapping[int, int]) -> set[tuple[int, int]]:
    by_group: dict[int, list[int]] = defaultdict(list)
    for track, group in groups.items():
        by_group[group].append(track)
    return {
        (a, b)
        for members in by_group.values()
        for a, b in combinations(sorted(members), 2)
    }


def compare_groups(
    groups: Mapping[int, int], trails: Mapping[int, str], min_share: float
) -> GroupingCheck:
    """Compare a grouping (track -> group) with trail ids (track -> trail)."""
    tracks = [t for t in groups if t in trails]
    found = {t: groups[t] for t in tracks}
    truth = {t: trails[t] for t in tracks}
    grouped, same_trail = _pairs(found), _pairs({t: hash(truth[t]) for t in tracks})
    both = grouped & same_trail
    trails_of_group: dict[int, set[str]] = defaultdict(set)
    for t in tracks:
        trails_of_group[found[t]].add(truth[t])

    sizes = Counter(truth.values())
    names = sorted(sizes, key=lambda n: (-sizes[n], n))
    splits = []
    for k, name in enumerate(names):
        members = [found[t] for t in tracks if truth[t] == name]
        per_group = Counter(members)
        splits.append(
            TrailSplit(
                label=f"Trail {chr(ord('A') + k)}" if k < 26 else f"Trail {k + 1}",
                hikes=len(members),
                groups=len(per_group),
                largest_group_share=max(per_group.values()) / len(members),
            )
        )
    return GroupingCheck(
        min_share=min_share,
        groups=len(trails_of_group),
        mixed_groups=sum(1 for s in trails_of_group.values() if len(s) > 1),
        pair_precision=len(both) / len(grouped) if grouped else None,
        pair_recall=len(both) / len(same_trail) if same_trail else None,
        trails=tuple(splits),
    )


def check_route_groups(
    items: Iterable[tuple[str, bytes]],
    trail_of_file: Mapping[str, str],
    *,
    min_shares: Sequence[float] = DEFAULT_MIN_SHARES,
) -> RepeatReport:
    """Group the eligible hikes at each ``min_share`` and compare with the
    trail ids. ``trail_of_file`` maps a file name to its trail id."""
    tracks: list[tuple[int, alpha.Track]] = []
    trails: dict[int, str] = {}
    without_trail = 0
    for file_name, raw in items:
        try:
            document = alpha.read_file(raw, file_name)
        except alpha.GpxReadError:
            continue
        for source in document.tracks:
            analysis = alpha.analyse(source.track)
            if isinstance(
                alpha.sample_from_summary(analysis.summary, track_id=0, group=0), str
            ):
                continue  # not eligible, as in the benchmark
            track_id = len(tracks) + 1
            tracks.append((track_id, source.track))
            trail = trail_of_file.get(file_name)
            if trail is None:
                without_trail += 1
            else:
                trails[track_id] = trail

    checks = []
    for share in min_shares:
        params = alpha.RouteGroupParams(min_share=share)
        groups: dict[int, int] = {t: t for t, _ in tracks}  # alone by default
        for k, group in enumerate(alpha.route_groups(tracks, params=params)):
            for member in group.members:
                groups[member.track_id] = -(k + 1)
        checks.append(compare_groups(groups, trails, share))
    return RepeatReport(
        alpha_version=alpha.__version__,
        algorithm_version=alpha.ALGORITHM_VERSION,
        hikes=len(tracks),
        hikes_without_trail=without_trail,
        trails=len(set(trails.values())),
        checks=tuple(checks),
    )


def _pct(value: float | None) -> str:
    return "-" if value is None else f"{value * 100:.0f}%"


def format_repeats_markdown(report: RepeatReport, attribution: str | None) -> str:
    lines = [
        "# Route groups against the log's trail names",
        "",
        f"- ALPHA `{report.alpha_version}`, algorithm `{report.algorithm_version}`",
        f"- {report.hikes} eligible hikes on {report.trails} named trails"
        + (
            f" ({report.hikes_without_trail} without a trail name)"
            if report.hikes_without_trail
            else ""
        ),
        "- Pair precision: of the pairs ALPHA groups together, the share on the "
        "same trail. Pair recall: of the pairs on the same trail, the share "
        "ALPHA groups together.",
        "- A trail can be walked as different loops, so splitting a trail is not "
        "by itself an error; a mixed group is.",
        "",
        "| min_share | Groups | Mixed groups | Pair precision | Pair recall |",
        "|---|---|---|---|---|",
    ]
    for c in report.checks:
        lines.append(
            f"| {c.min_share:g} | {c.groups} | {c.mixed_groups} | "
            f"{_pct(c.pair_precision)} | {_pct(c.pair_recall)} |"
        )
    for c in report.checks:
        lines += [
            "",
            f"## Per trail at min_share {c.min_share:g}",
            "",
            "| Trail | Hikes | Groups | Largest group |",
            "|---|---|---|---|",
        ]
        for t in c.trails:
            lines.append(
                f"| {t.label} | {t.hikes} | {t.groups} | "
                f"{_pct(t.largest_group_share)} |"
            )
    if attribution:
        lines += ["", f"Data: {attribution}"]
    lines.append("")
    return "\n".join(lines)
