#!/usr/bin/env python3
"""Assemble dist/ from web/, content-hashing every asset URL.

index.html is served with a short cache and the JS/CSS with a long one, so a
deploy that changes app.js without changing its name leaves returning visitors on
old code. That is not theoretical: it hid a fix for a full deploy cycle.

Ironically the fix is to make the file name lie less. Each asset gets a query
string derived from its own bytes, so a changed file always has a new URL and the
long cache stays honest.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DIST = ROOT / "dist"

ASSETS = ["style.css", "course.css", "app.js", "course.js", "vendor/d3.v7.min.js"]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def main() -> int:
    if not DIST.exists():
        raise SystemExit("dist/ missing: run scripts/build_graph.py first")

    # Copy everything except index.html, which is rewritten below.
    for source in sorted(WEB.rglob("*")):
        if source.is_dir() or source.name == "index.html":
            continue
        target = DIST / source.relative_to(WEB)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    html = (WEB / "index.html").read_text(encoding="utf-8")
    for asset in ASSETS:
        path = WEB / asset
        if not path.exists():
            raise SystemExit(f"index.html references {asset} but web/{asset} is missing")
        token = f"./{asset}"
        if token not in html:
            raise SystemExit(f"index.html does not reference {token}")
        html = html.replace(token, f"{token}?v={digest(path)}")

    (DIST / "index.html").write_text(html, encoding="utf-8")

    stamped = ", ".join(f"{asset}@{digest(WEB / asset)}" for asset in ASSETS)
    print(f"Bundled {len(ASSETS)} hashed assets -> dist/  ({stamped})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
