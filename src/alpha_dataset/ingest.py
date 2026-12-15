"""Controlled ingestion of approved public datasets into ``data/raw/``.

Every download checks ``require_approved(dataset_id)`` first so unverified or
rejected collections can never be fetched. Raw track files are written only to
``data/raw/<dataset_id>/`` (git-ignored).
"""

import csv
import io
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from alpha_dataset import __version__
from alpha_dataset.manifest import require_approved

HIKEALONG_CSV_URL = "https://hikealongtours.com/data/hikes.csv"
HIKEALONG_ALLOWED_HOST = "hikealongtours.com"
_SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_USER_AGENT = f"alpha-dataset/{__version__} (public benchmark; open-data)"


@dataclass(frozen=True)
class FetchResult:
    """Aggregate download outcome for an approved dataset."""

    dataset_id: str
    target_dir: Path
    access_date_utc: str
    total_listed: int
    downloaded: int
    skipped_existing: int
    not_found: int
    failed: int


def parse_hikealong_csv(csv_text: str) -> list[tuple[str, str]]:
    """Extract ``(hike_slug, gpx_url)`` pairs from HikeAlong's ``hikes.csv``.

    Validates that every URL is HTTPS on ``hikealongtours.com`` under
    ``/hikes/<slug>/`` and deduplicates by slug while preserving order.
    """
    reader = csv.DictReader(io.StringIO(csv_text))
    if reader.fieldnames is None or "url" not in reader.fieldnames:
        raise ValueError("HikeAlong CSV is missing required 'url' column.")

    seen: set[str] = set()
    entries: list[tuple[str, str]] = []
    for row in reader:
        raw_url = (row.get("url") or "").strip()
        if not raw_url:
            continue
        parsed = urlparse(raw_url)
        if parsed.scheme != "https" or parsed.netloc != HIKEALONG_ALLOWED_HOST:
            raise ValueError(f"Unexpected HikeAlong URL host or scheme: {raw_url!r}")
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) != 2 or parts[0] != "hikes":
            raise ValueError(f"Unexpected HikeAlong URL path: {raw_url!r}")
        slug = parts[1]
        if not _SAFE_SLUG_RE.match(slug):
            raise ValueError(f"Unsafe HikeAlong slug: {slug!r}")
        if slug in seen:
            continue
        seen.add(slug)
        gpx_url = f"https://{HIKEALONG_ALLOWED_HOST}/hikes/{slug}/track.gpx"
        entries.append((slug, gpx_url))
    return entries


HIKEALONG_INDEX_NAME = "hikes.csv"  # kept beside the GPX files (git-ignored)


def parse_hikealong_trails(csv_text: str) -> dict[str, str]:
    """Map each hike slug to its ``trail`` id from HikeAlong's ``hikes.csv``.

    Hikes without a trail id are left out. The slugs come from the same
    validated URLs as ``parse_hikealong_csv``.
    """
    slugs = parse_hikealong_csv(csv_text)
    by_url = {gpx_url.rsplit("/", 2)[-2]: slug for slug, gpx_url in slugs}
    reader = csv.DictReader(io.StringIO(csv_text))
    if reader.fieldnames is None or "trail" not in reader.fieldnames:
        raise ValueError("HikeAlong CSV is missing the 'trail' column.")
    trails: dict[str, str] = {}
    for row in reader:
        parts = [
            p for p in urlparse((row.get("url") or "").strip()).path.split("/") if p
        ]
        trail = (row.get("trail") or "").strip()
        if len(parts) == 2 and parts[1] in by_url and trail:
            trails.setdefault(parts[1], trail)
    return trails


def _http_get_bytes(url: str, *, timeout_s: float) -> bytes:
    request = Request(url, headers={"User-Agent": _USER_AGENT})
    with urlopen(request, timeout=timeout_s) as response:
        data: bytes = response.read()
        return data


def _download_one(
    slug: str,
    gpx_url: str,
    target_dir: Path,
    *,
    force: bool,
    timeout_s: float,
) -> str:
    dest = target_dir / f"{slug}.gpx"
    if dest.exists() and not force:
        return "skipped"
    try:
        raw = _http_get_bytes(gpx_url, timeout_s=timeout_s)
    except HTTPError as exc:
        if exc.code == 404:
            return "not_found"
        return "failed"
    except (URLError, HTTPException, TimeoutError, OSError):
        return "failed"
    dest.write_bytes(raw)
    return "downloaded"


def _fetch_hikealong(
    target_dir: Path,
    *,
    force: bool,
    timeout_s: float,
    max_workers: int,
) -> FetchResult:
    target_dir.mkdir(parents=True, exist_ok=True)
    csv_bytes = _http_get_bytes(HIKEALONG_CSV_URL, timeout_s=timeout_s)
    entries = parse_hikealong_csv(csv_bytes.decode("utf-8"))
    # The index (trail ids for the repeat check, plan step 1.5) stays local
    # with the tracks.
    (target_dir / HIKEALONG_INDEX_NAME).write_bytes(csv_bytes)

    counts = {"downloaded": 0, "skipped": 0, "not_found": 0, "failed": 0}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [
            pool.submit(
                _download_one,
                slug,
                gpx_url,
                target_dir,
                force=force,
                timeout_s=timeout_s,
            )
            for slug, gpx_url in entries
        ]
        for future in futures:
            counts[future.result()] += 1

    return FetchResult(
        dataset_id="hikealong",
        target_dir=target_dir,
        access_date_utc=datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        total_listed=len(entries),
        downloaded=counts["downloaded"],
        skipped_existing=counts["skipped"],
        not_found=counts["not_found"],
        failed=counts["failed"],
    )


def fetch_dataset(
    dataset_id: str,
    data_dir: Path,
    *,
    force: bool = False,
    timeout_s: float = 30.0,
    max_workers: int = 4,
) -> FetchResult:
    """Download an approved dataset into ``data_dir / dataset_id``."""
    entry = require_approved(dataset_id)
    target_dir = data_dir / entry.dataset_id
    if entry.dataset_id == "hikealong":
        return _fetch_hikealong(
            target_dir,
            force=force,
            timeout_s=timeout_s,
            max_workers=max_workers,
        )
    raise ValueError(
        f"No automated fetcher implemented for approved dataset {dataset_id!r}."
    )
