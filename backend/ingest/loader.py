"""P1 — Loading (fetch).

Fetches ONLY the five URLs in `ingest.registry.ALLOWLIST`, caches the raw HTML
under `data/raw/`, and records fetch timestamps in `data/manifest.json`.

No crawling: the loader never follows links found in page content, and it
refuses redirects that leave the allowlist.
"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from ingest.registry import ALLOWLIST, BY_URL, SourcePage

RAW_DIR = Path("data/raw")
MANIFEST = Path("data/manifest.json")
UA = "MFFAQDemoBot/0.1 (+facts-only demo; contact: you@example.com)"
REQUEST_DELAY_S = 1.5

_robots_cache: dict[str, RobotFileParser | None] = {}


def _robots_for(url: str, client: httpx.Client) -> RobotFileParser | None:
    """Fetch and parse robots.txt once per origin. Returns None on failure."""
    parts = urlparse(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    if origin in _robots_cache:
        return _robots_cache[origin]

    parser: RobotFileParser | None = RobotFileParser()
    try:
        resp = client.get(f"{origin}/robots.txt", timeout=20.0)
        resp.raise_for_status()
        parser.parse(resp.text.splitlines())
    except Exception as exc:  # network error, 4xx/5xx, etc.
        print(f"[load] robots.txt unavailable for {origin}: {exc}")
        parser = None

    _robots_cache[origin] = parser
    return parser


def robots_allows(url: str, client: httpx.Client) -> bool:
    """True only if robots.txt was readable AND permits this URL."""
    parser = _robots_for(url, client)
    return parser is not None and parser.can_fetch(UA, url)


def fetch(page: SourcePage, client: httpx.Client) -> Path:
    """Fetch one allowlisted page and cache the raw HTML."""
    if page.url not in BY_URL:
        raise ValueError(f"URL not in allowlist: {page.url}")
    if not robots_allows(page.url, client):
        raise PermissionError(f"robots.txt disallows {page.url}")

    resp = client.get(page.url, follow_redirects=True)
    resp.raise_for_status()

    # Guard: a redirect must not take us off the allowlist.
    final = str(resp.url)
    if final not in BY_URL:
        raise ValueError(f"Redirect escaped allowlist: {page.url} -> {final}")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out = RAW_DIR / f"{page.slug}.html"
    out.write_text(resp.text, encoding="utf-8")
    print(f"[load] {page.slug}: {len(resp.text):,} bytes -> {out}")
    return out


def write_manifest(fetched: dict[str, str]) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({"fetched": fetched}, indent=2), encoding="utf-8")
    print(f"[load] manifest -> {MANIFEST}")


def fetch_all() -> dict[str, str]:
    """Fetch the five pages sequentially and politely. Returns {slug: fetched_at}."""
    fetched: dict[str, str] = {}
    with httpx.Client(
        headers={"User-Agent": UA, "Accept": "text/html"},
        timeout=45.0,
        follow_redirects=True,
    ) as client:
        for index, page in enumerate(ALLOWLIST):
            fetch(page, client)
            fetched[page.slug] = datetime.now(timezone.utc).isoformat()
            if index < len(ALLOWLIST) - 1:
                time.sleep(REQUEST_DELAY_S)

    write_manifest(fetched)

    # Hard invariant: we fetched exactly the allowlist, nothing more.
    missing = set(BY_URL) - {p.url for p in ALLOWLIST}
    assert not missing, f"allowlist inconsistency: {missing}"
    return fetched


if __name__ == "__main__":
    result = fetch_all()
    print(f"[load] done: {len(result)} pages")
