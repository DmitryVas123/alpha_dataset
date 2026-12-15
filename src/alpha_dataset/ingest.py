"""Controlled ingestion of approved public datasets into ``data/raw/``.

Every download checks ``require_approved(dataset_id)`` first so unverified or
rejected collections can never be fetched. Raw track files are written only to
``data/raw/<dataset_id>/`` (git-ignored).
"""

import contextlib
import csv
import gzip
import io
import re
import time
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
OSM_HIKING_TRACES_URL = "https://www.openstreetmap.org/traces/tag/hiking"
OSM_TRACE_DATA_TEMPLATE = "https://www.openstreetmap.org/traces/{trace_id}/data"
DEFAULT_OSM_LIMIT = 200
_SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_OSM_TRACE_ID_RE = re.compile(r"/traces/(\d+)\b")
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
    if raw[:2] == b"\x1f\x8b":
        with contextlib.suppress(OSError):
            raw = gzip.decompress(raw)
    dest.write_bytes(raw)
    return "downloaded"


def parse_osm_trace_ids_html(html: str) -> list[int]:
    """Extract unique numeric OSM trace IDs from a ``/traces/tag/...`` page."""
    seen: set[int] = set()
    ids: list[int] = []
    for match in _OSM_TRACE_ID_RE.finditer(html):
        trace_id = int(match.group(1))
        if trace_id not in seen:
            seen.add(trace_id)
            ids.append(trace_id)
    return ids


def _fetch_osm_hiking(
    target_dir: Path,
    *,
    limit: int,
    force: bool,
    timeout_s: float,
    max_workers: int,
) -> FetchResult:
    target_dir.mkdir(parents=True, exist_ok=True)
    trace_ids: list[int] = []
    seen: set[int] = set()
    before: int | None = None

    while len(trace_ids) < limit:
        url = (
            f"{OSM_HIKING_TRACES_URL}?before={before}"
            if before is not None
            else OSM_HIKING_TRACES_URL
        )
        page_html = _http_get_bytes(url, timeout_s=timeout_s).decode(
            "utf-8", errors="replace"
        )
        page_ids = parse_osm_trace_ids_html(page_html)
        new_ids = [tid for tid in page_ids if tid not in seen]
        if not new_ids:
            break
        for tid in new_ids:
            seen.add(tid)
            trace_ids.append(tid)
            if len(trace_ids) >= limit:
                break
        before = min(page_ids)
        if len(trace_ids) < limit:
            time.sleep(0.25)

    entries = [
        (f"osm_{tid}", OSM_TRACE_DATA_TEMPLATE.format(trace_id=tid))
        for tid in trace_ids
    ]
    counts = {"downloaded": 0, "skipped": 0, "not_found": 0, "failed": 0}
    polite_workers = max(1, min(max_workers, 2))
    with ThreadPoolExecutor(max_workers=polite_workers) as pool:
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
        dataset_id="osm_hiking",
        target_dir=target_dir,
        access_date_utc=datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        total_listed=len(entries),
        downloaded=counts["downloaded"],
        skipped_existing=counts["skipped"],
        not_found=counts["not_found"],
        failed=counts["failed"],
    )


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
    limit: int | None = None,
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
    if entry.dataset_id == "osm_hiking":
        effective_limit = DEFAULT_OSM_LIMIT if limit is None else max(1, limit)
        return _fetch_osm_hiking(
            target_dir,
            limit=effective_limit,
            force=force,
            timeout_s=timeout_s,
            max_workers=max_workers,
        )
    raise ValueError(
        f"No automated fetcher implemented for approved dataset {dataset_id!r}."
    )
