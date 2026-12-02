#!/usr/bin/env python3
"""Fetch every cited URL and report what actually answers.

The compiler can prove a note cites what it lists. Only the network can prove the
citation exists. This is the check that stops an agent from writing a confident,
well-formed, entirely fictional source list.

    python scripts/check_sources.py                 # everything in vault/
    python scripts/check_sources.py --only vault/03-works/foo.md
    python scripts/check_sources.py --refresh       # ignore the cache
    python scripts/check_sources.py --changed       # only notes edited since the last run
    python scripts/check_sources.py --json

Classification:
  ok       a 2xx answered
  blocked  401/403/429 from a host that filters non-browser clients (still real)
  dead     anything else, including DNS failure, 404, 410, and 5xx

Exit code is 1 when anything is dead, so it can gate a pipeline run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAULT = ROOT / "vault"
CACHE = ROOT / ".cache" / "sources.json"
NOTES_CACHE = ROOT / ".cache" / "sources-notes.json"

# The graph builder already knows how to pull a URL out of prose without
# cutting Wikipedia titles at the first closing paren; one extractor, one
# answer, so the checker and the gate never disagree about what is cited.
from build_graph import extract_urls as _extract_urls  # noqa: E402
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
# Hosts that answer a headless client with 403 while serving browsers normally.
BLOCKING_HOSTS = (
    "theguardian.com",
    "nytimes.com",
    "wsj.com",
    "ft.com",
    "economist.com",
    "wikipedia.org",
    "forbes.com",
    # Same pattern: 403 to urllib, full page through the extractor. Verified
    # 2026-12-01 on /entertainment/2022/08/oregon-filmed-the-rehearsal-inspires-
    # critical-debate-intensely-comical-or-cruel.html, cited in consent-form.
    "oregonlive.com",
    # Both serve a Cloudflare challenge to urllib with any user agent, and serve the
    # page normally to a browser or to the extractor. Verified by reading them.
    "tvshowtranscripts.ourboard.org",
    "kark.com",
    # Same pattern: Cloudflare or an edge rule answers 403 to urllib and the
    # page loads normally in a browser and through the extractor. Verified by
    # fetching each one before adding it.
    "ew.com",
    "letterboxd.com",
    "thewalrus.ca",
    "tvtropes.org",
    "voicemag.uk",
    "themoviedb.org",
    "podscan.fm",
    "thehill.com",
    "commercialappeal.com",
    # PubPub journals answer 403 to urllib with any user agent and load normally
    # through the extractor. Verified 2026-11-30 on /pub/replication-as-revelation,
    # whose PDF on assets.pubpub.org serves 200.
    "invisibleculturejournal.com",
    # Serves 403 to urllib with any user agent behind Cloudflare, and the page
    # loads normally through the extractor. Verified 2026-11-28 on the essay and
    # the film page below.
    "criterion.com",
    # Both answer urllib with 403 through Cloudflare and load normally through the
    # extractor. Verified 2026-11-28 on the Some Kind of Heaven review and interview
    # cited in vault/03-works/some-kind-of-heaven.md.
    "rogerebert.com",
    "filmmakermagazine.com",
)


def normalise(url: str) -> str:
    return url.strip().rstrip("/").rstrip(".,;:")


def note_urls(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    return {normalise(u) for u in _extract_urls(text)}


def collect(only: list[Path] | None) -> dict[str, set[str]]:
    """url -> set of notes that cite it."""
    sources: dict[str, set[str]] = {}
    paths = only or sorted(VAULT.rglob("*.md"))
    for path in paths:
        for url in note_urls(path):
            sources.setdefault(url, set()).add(str(path.relative_to(ROOT)))
    return sources


def load_cache() -> dict:
    if CACHE.exists():
        try:
            return json.loads(CACHE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def save_cache(cache: dict) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def fetch(url: str, timeout: int, attempts: int = 3) -> dict:
    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-CA,en;q=0.9",
    }
    started = time.time()
    for attempt in range(attempts):
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read(4096)
                return {
                    "status": response.status,
                    "kind": "ok",
                    "final_url": response.geturl(),
                    "bytes": len(body),
                    "ms": int((time.time() - started) * 1000),
                }
        except urllib.error.HTTPError as error:
            host = url.split("/")[2].lower()
            blocking = any(host.endswith(known) for known in BLOCKING_HOSTS)
            # 429 is a rate limit, not an obituary. Retry, and if it persists call
            # it blocked rather than dead: a throttled source still exists.
            if error.code == 429 and attempt < attempts - 1:
                time.sleep(2 * (attempt + 1))
                continue
            # urllib follows 301, 302, 303 and 307 but raises on 308, which some
            # hosts use for a trailing-slash canonical. Follow it once rather than
            # calling a live page dead.
            location = error.headers.get("Location") if error.headers else None
            if error.code in (301, 302, 307, 308) and location and attempt < attempts - 1:
                url = urllib.parse.urljoin(url, location)
                continue
            # A 308 with no usable Location, or one that points at the URL we just
            # asked for, means the host wants a trailing slash and will not tell a
            # non-browser client where. Ask once with the slash before calling it dead.
            if error.code == 308 and attempt < attempts - 1 and not location:
                url = url.rstrip("/") + "/"
                continue
            kind = "blocked" if error.code in (401, 403, 429) and blocking else "dead"
            if error.code == 429:
                kind = "blocked"
            return {
                "status": error.code,
                "kind": kind,
                "final_url": url,
                "bytes": 0,
                "ms": int((time.time() - started) * 1000),
            }
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            if attempt < attempts - 1:
                time.sleep(1 + attempt)
                continue
            return {
                "status": None,
                "kind": "dead",
                "final_url": url,
                "error": str(error)[:160],
                "ms": int((time.time() - started) * 1000),
            }
    raise AssertionError("unreachable")


def note_key(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def note_digests(paths: list[Path]) -> dict[str, str]:
    return {note_key(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def edited_since_last_run(paths: list[Path], state_path: Path | None = None) -> list[Path]:
    """Notes whose text changed, or that this script has never seen.

    A full pass over a few thousand notes is thousands of requests, so the gate runs
    on what changed and a full pass is a weekly job. The record is a digest per note,
    not a git diff: it works from a tarball, and a reverted edit still counts as one.
    """
    record = state_path or NOTES_CACHE
    previous: dict[str, str] = {}
    if record.exists():
        try:
            previous = json.loads(record.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            previous = {}
    current = note_digests(paths)
    changed = [path for path in paths if previous.get(note_key(path)) != current[note_key(path)]]
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", type=Path, help="specific note files")
    parser.add_argument("--refresh", action="store_true", help="ignore cached results")
    parser.add_argument("--max-age", type=int, default=168, help="cache age in hours")
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--changed", action="store_true", help="only notes edited since the last run")
    parser.add_argument("--jobs", type=int, default=4, help="parallel fetches")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    only = [p if p.is_absolute() else ROOT / p for p in args.only] if args.only else None
    if only is None and args.changed:
        only = edited_since_last_run(sorted(VAULT.rglob("*.md")))
        if not only:
            print("no note changed since the last run")
            return 0
        print(f"{len(only)} note(s) changed since the last run")
    cited = collect(only)
    cache = load_cache()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=args.max_age)

    results: dict[str, dict] = {}
    pending: list[str] = []
    for url in sorted(cited):
        cached = cache.get(url)
        fresh = False
        if cached and not args.refresh:
            try:
                fresh = datetime.fromisoformat(cached["checked_at"]) > cutoff
            except (KeyError, ValueError):
                fresh = False
        if fresh:
            results[url] = cached
        else:
            pending.append(url)

    # Fetch in a small pool. Four connections is polite to the outlets that answer
    # at all, and a sequential pass over a few thousand URLs is an afternoon.
    if pending:
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            for url, result in zip(
                pending, pool.map(lambda item: fetch(item, args.timeout), pending)
            ):
                result["checked_at"] = datetime.now(timezone.utc).isoformat(
                    timespec="seconds"
                )
                cache[url] = result
                results[url] = result

    save_cache(cache)

    dead = [url for url, result in results.items() if result["kind"] == "dead"]
    blocked = [url for url, result in results.items() if result["kind"] == "blocked"]

    if args.json:
        print(
            json.dumps(
                {
                    "checked": len(results),
                    "ok": len(results) - len(dead) - len(blocked),
                    "blocked": len(blocked),
                    "dead": len(dead),
                    "results": {url: results[url] for url in sorted(results)},
                },
                indent=2,
            )
        )
    else:
        for url in sorted(results):
            result = results[url]
            label = {"ok": "ok     ", "blocked": "blocked", "dead": "DEAD   "}[result["kind"]]
            status = result.get("status") or "err"
            notes = ", ".join(sorted(cited[url]))
            print(f"{label} {status:>4} {url}")
            if args.only:
                print(f"         cited by {notes}")
            elif result["kind"] == "dead":
                print(f"         cited by {notes}")
        print(
            f"\n{len(results)} URLs: {len(results) - len(dead) - len(blocked)} ok, "
            f"{len(blocked)} blocked by bot filtering, {len(dead)} dead"
        )

    if dead:
        print("\nDead citations must be replaced or the claim cut.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
