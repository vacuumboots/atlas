#!/usr/bin/env python3
"""
Compile an Obsidian Markdown vault with typed YAML edges into a validated
index.json bundle plus one JSON body per note for the static web map.

Four passes:
  1. Discovery and schema validation.
  2. Explicit typed edge resolution against the node index.
  3. Body wikilink extraction (secondary 'mentions' edges) plus HTML rendering.
  4. Degree metrics and deterministic output.

Exit code 0 on success, 1 on any validation error.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import markdown
import yaml

from layout import compute as compute_layout

ROOT_DIR = Path(__file__).resolve().parent.parent
VAULT_DIR = ROOT_DIR / "vault"
DIST_DIR = ROOT_DIR / "dist"
OUTPUT_FILE = DIST_DIR / "index.json"
NOTES_DIR = DIST_DIR / "notes"

REQUIRED_FIELDS = {"title", "type", "summary"}
ALLOWED_TYPES = {
    "person",
    "persona",
    "work",
    "broadcast-segment",
    "mechanism",
    "artifact",
}

# Folder -> node types allowed inside it. Keeps the tree readable and stops a
# persona from quietly living in 01-people.
FOLDER_TYPES = {
    "01-people": {"person"},
    "02-personas": {"persona"},
    "03-works": {"work", "broadcast-segment"},
    "04-mechanisms": {"mechanism"},
    "05-artifacts": {"artifact"},
}

ALLOWED_ERAS = {
    "theranos",
    "canadian-prequel",
    "comedy-central",
    "streaming-synthesis",
    "a24-meta",
}

# Direction of every predicate, so the schema is learnable:
#   created_persona        person -> persona
#   portrayed_by           person|persona -> person
#   reenacts               person -> person|persona
#   appeared_in            person|persona -> work
#   directed_or_created    person -> work
#   produced               person -> work (producer credit)
#   bridges                person -> person
#   uses_mechanism         work -> mechanism
#   prefigures             work|mechanism -> work|mechanism
#   featured_artifact      work|persona -> artifact
#   part_of                work -> work (an episode belongs to a series)
ALLOWED_PREDICATES = {
    "created_persona",
    "portrayed_by",
    "reenacts",
    "appeared_in",
    "directed_or_created",
    "produced",
    "bridges",
    "uses_mechanism",
    "prefigures",
    "featured_artifact",
    "part_of",
}

WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
URL_RE = re.compile(r"https?://[^\s\]\"'<>]+")


def normalise_url(url: str) -> str:
    """Compare URLs without trailing slashes or trailing punctuation."""
    return url.strip().rstrip("/").rstrip(".,;:")


def extract_urls(text: str) -> set[str]:
    """Pull URLs out of prose.

    Parentheses are allowed inside a URL and then balanced off the end, because
    Wikipedia titles have them: cutting at the first ) turns
    /wiki/The_Night_Before_(2015_film) into /wiki/The_Night_Before_(2015_film
    which then looks like a citation the frontmatter does not list.
    """
    urls = set()
    for match in URL_RE.finditer(text):
        # Sentence punctuation first, because a citation at the end of a clause
        # arrives as "https://x/wiki/Title))." and the paren balance below never
        # sees it while the full stop is still attached.
        url = match.group(0).rstrip(".,;:")
        while url.endswith(")") and url.count(")") > url.count("("):
            url = url[:-1]
        urls.add(normalise_url(url.rstrip(".,;:")))
    return urls


def split_frontmatter(raw_text: str, filepath: Path) -> tuple[dict[str, Any], str]:
    """Split YAML frontmatter from the Markdown body."""
    if not raw_text.startswith("---"):
        raise ValueError(f"{filepath}: missing YAML frontmatter block")
    parts = raw_text.split("---", 2)
    if len(parts) < 3:
        raise ValueError(f"{filepath}: malformed YAML frontmatter delimiters")
    meta = yaml.safe_load(parts[1]) or {}
    if not isinstance(meta, dict):
        raise ValueError(f"{filepath}: frontmatter must parse to a YAML mapping")
    return meta, parts[2].strip()


def slugify_target(raw_target: str) -> str:
    """Normalise a wikilink target: drop folder prefix, heading anchor, .md."""
    target = raw_target.split("#", 1)[0].strip()
    if "/" in target:
        target = target.rsplit("/", 1)[-1]
    if target.endswith(".md"):
        target = target[: -len(".md")]
    return target.strip().lower()


def expected_type(md_path: Path) -> set[str] | None:
    try:
        folder = md_path.parent.name
    except IndexError:
        return None
    return FOLDER_TYPES.get(folder)


def build(strict: bool = False) -> int:
    errors: list[str] = []
    warnings: list[str] = []
    nodes: dict[str, dict[str, Any]] = {}
    bodies: dict[str, str] = {}

    if not VAULT_DIR.exists():
        print(f"ERROR: vault directory not found at {VAULT_DIR}", file=sys.stderr)
        return 1

    md_files = sorted(VAULT_DIR.rglob("*.md"))
    if not md_files:
        print(f"ERROR: no Markdown files found in {VAULT_DIR}", file=sys.stderr)
        return 1

    # Pass 1: load and validate nodes
    for md_path in md_files:
        slug = md_path.stem.lower()
        rel_path = md_path.relative_to(ROOT_DIR).as_posix()

        if slug in nodes:
            errors.append(f"{rel_path}: duplicate node slug '{slug}'")
            continue

        try:
            meta, body = split_frontmatter(md_path.read_text(encoding="utf-8"), md_path)
        except Exception as exc:  # noqa: BLE001 - report, keep scanning
            errors.append(str(exc))
            continue

        missing = REQUIRED_FIELDS - set(meta.keys())
        if missing:
            errors.append(f"{rel_path}: missing required fields {sorted(missing)}")

        node_type = meta.get("type", "")
        if node_type not in ALLOWED_TYPES:
            errors.append(
                f"{rel_path}: invalid type '{node_type}'. Allowed: {sorted(ALLOWED_TYPES)}"
            )

        allowed_here = expected_type(md_path)
        if allowed_here and node_type not in allowed_here:
            errors.append(
                f"{rel_path}: type '{node_type}' does not belong in "
                f"{md_path.parent.name}/ (allowed: {sorted(allowed_here)})"
            )

        era = meta.get("era")
        if era and era not in ALLOWED_ERAS:
            errors.append(
                f"{rel_path}: unknown era '{era}'. Allowed: {sorted(ALLOWED_ERAS)}"
            )

        edges_field = meta.get("edges") or {}
        if not isinstance(edges_field, dict):
            errors.append(f"{rel_path}: 'edges' must be a YAML mapping")
            edges_field = {}

        nodes[slug] = {
            "id": slug,
            "title": meta.get("title", slug),
            "type": node_type,
            "medium": meta.get("medium"),
            "network_or_studio": meta.get("network_or_studio"),
            "era": era or "unknown",
            "year_start": meta.get("year_start"),
            "year_end": meta.get("year_end"),
            "summary": meta.get("summary", ""),
            "tags": meta.get("tags") or [],
            "sources": meta.get("sources") or [],
            "source_path": rel_path,
            "raw_edges": edges_field,
            "in_degree": 0,
            "out_degree": 0,
            "degree": 0,
        }
        bodies[slug] = body

    # Pass 2: resolve explicit typed edges
    edges: list[dict[str, Any]] = []
    explicit_pairs: set[tuple[str, str]] = set()

    for source_id, node in nodes.items():
        rel_path = node["source_path"]
        raw_edges: dict[str, Any] = node.pop("raw_edges")

        for predicate, targets in raw_edges.items():
            if predicate not in ALLOWED_PREDICATES:
                errors.append(
                    f"{rel_path}: unknown predicate '{predicate}'. "
                    f"Allowed: {sorted(ALLOWED_PREDICATES)}"
                )
                continue
            if targets is None:
                continue
            if not isinstance(targets, list):
                errors.append(f"{rel_path}: predicate '{predicate}' must map to a list")
                continue
            for raw_target in targets:
                target_id = slugify_target(str(raw_target))
                if target_id not in nodes:
                    errors.append(
                        f"{rel_path}: broken edge '{predicate}' -> '{target_id}' "
                        f"(no such node)"
                    )
                    continue
                if (source_id, predicate, target_id) in explicit_pairs:
                    warnings.append(
                        f"{rel_path}: duplicate edge {predicate} -> {target_id}"
                    )
                    continue
                edges.append(
                    {
                        "id": f"{source_id}--{predicate}--{target_id}",
                        "source": source_id,
                        "target": target_id,
                        "predicate": predicate,
                        "explicit": True,
                    }
                )
                explicit_pairs.add((source_id, predicate, target_id))

    # Pass 3: body wikilinks become 'mentions' edges and clickable HTML
    converter = markdown.Markdown(extensions=["fenced_code", "tables", "sane_lists"])
    mentioned_pairs: set[tuple[str, str]] = set()

    for source_id, body in bodies.items():
        rel_path = nodes[source_id]["source_path"]
        mentioned: set[str] = set()

        def replace(match: re.Match[str], rel_path: str = rel_path) -> str:
            raw_target = match.group(1)
            alias = match.group(2)
            target_id = slugify_target(raw_target)
            if target_id not in nodes:
                errors.append(f"{rel_path}: broken body wikilink [[{raw_target}]]")
                return alias or raw_target
            mentioned.add(target_id)
            label = alias.strip() if alias else nodes[target_id]["title"]
            return (
                f'<a href="#node={target_id}" class="wikilink" '
                f'data-node-id="{target_id}">{label}</a>'
            )

        processed = WIKILINK_RE.sub(replace, body)
        converter.reset()
        # External citations open in a new tab; internal wikilinks stay in the app.
        html_out = converter.convert(processed)
        html_out = re.sub(
            r'<a href="(https?://[^"]+)"',
            r'<a href="\1" target="_blank" rel="noopener"',
            html_out,
        )
        nodes[source_id]["html"] = html_out
        nodes[source_id]["cited_urls"] = extract_urls(body)

        for target_id in sorted(mentioned):
            if target_id == source_id:
                continue
            if (source_id, "mentions", target_id) in explicit_pairs:
                continue
            if (source_id, target_id) in mentioned_pairs:
                continue
            mentioned_pairs.add((source_id, target_id))
            edges.append(
                {
                    "id": f"{source_id}--mentions--{target_id}",
                    "source": source_id,
                    "target": target_id,
                    "predicate": "mentions",
                    "explicit": False,
                }
            )

    # Pass 4: degree metrics
    for edge in edges:
        nodes[edge["source"]]["out_degree"] += 1
        nodes[edge["target"]]["in_degree"] += 1
    for node in nodes.values():
        node["degree"] = node["in_degree"] + node["out_degree"]
        if node["degree"] == 0:
            warnings.append(f"{node['source_path']}: orphan node (no edges either way)")
        if not node["sources"]:
            warnings.append(f"{node['source_path']}: no sources listed")
        else:
            listed = {
                normalise_url(s) for s in node["sources"] if isinstance(s, str)
            }
            cited = node.get("cited_urls", set())
            for url in sorted(cited - listed):
                errors.append(
                    f"{node['source_path']}: body cites {url} "
                    f"but it is not in the frontmatter sources"
                )
            for url in sorted(listed - cited):
                warnings.append(
                    f"{node['source_path']}: source listed but never cited in the body: {url}"
                )
            # A cameo note is two hundred words about ninety seconds of screen
            # time, and there is often exactly one page that records the role.
            # Demanding a second source there buys a padded citation, not evidence.
            body_words = len(nodes[node["id"]].get("html", "").split())
            cameo = "cameo" in (nodes[node["id"]].get("tags") or []) and body_words < 320
            if len(listed) < 2 and not cameo:
                warnings.append(
                    f"{node['source_path']}: only one source; a single page cannot "
                    f"defend a whole note"
                )
        node.pop("cited_urls", None)

    if errors:
        print(f"Build failed with {len(errors)} error(s):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        if warnings:
            print(f"\n{len(warnings)} warning(s):", file=sys.stderr)
            for warn in warnings:
                print(f"  - {warn}", file=sys.stderr)
        return 1

    for warn in warnings:
        print(f"warning: {warn}", file=sys.stderr)
    if strict and warnings:
        print("Strict mode: warnings are errors.", file=sys.stderr)
        return 1

    node_list = [nodes[k] for k in sorted(nodes)]
    edge_list = sorted(edges, key=lambda e: e["id"])

    # The map loads an index and fetches one body per click. A rendered note body
    # in every node makes a single file tens of megabytes at a few thousand nodes,
    # which is the first thing that breaks at scale: the browser parses all of it
    # before the first circle appears. The index keeps what the map, the search and
    # the lesson layer need; the prose and the source list live in their own file.
    index_nodes: list[dict] = []
    note_files: dict[str, dict] = {}
    for node in node_list:
        note_files[node["id"]] = {
            "id": node["id"],
            "html": node["html"],
            "sources": node["sources"],
        }
        lean = {
            key: value
            for key, value in node.items()
            if key not in ("html", "sources", "source_path")
        }
        lean["source_count"] = len(node["sources"])
        index_nodes.append(lean)

    # Positions are part of the artifact and part of its identity: computed once
    # here, drawn as data in the browser. See scripts/layout.py for why the
    # simulation moved out of the page. They go in before the hash so the hash
    # still describes the bytes that ship.
    positions = compute_layout(index_nodes, edge_list)
    for node in index_nodes:
        x, y = positions[node["id"]]
        node["x"] = x
        node["y"] = y

    # Deterministic output: no wall-clock timestamps in the payload. A build on
    # the runner and a build on a laptop must produce identical bytes, or every
    # deploy shows a diff and no shipped file can be hash-verified against source.
    # content_hash covers the bodies too, so a prose edit that leaves the index
    # untouched still changes the hash. SOURCE_DATE_EPOCH gives an opt-in build
    # stamp without breaking that.
    digest = hashlib.sha256(
        json.dumps(
            {
                "nodes": index_nodes,
                "edges": edge_list,
                "notes": [
                    [node_id, note_files[node_id]["html"]]
                    for node_id in sorted(note_files)
                ],
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    meta = {
        "content_hash": digest,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "types": sorted({n["type"] for n in nodes.values()}),
        "eras": sorted({n["era"] for n in nodes.values()}),
        "predicates": sorted(Counter(e["predicate"] for e in edges)),
        "year_min": min(
            (n["year_start"] for n in nodes.values() if n["year_start"]), default=0
        ),
        "year_max": max(
            (n["year_start"] for n in nodes.values() if n["year_start"]), default=0
        ),
        "layout": "precomputed",
    }
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch and epoch.isdigit():
        meta["built_at"] = datetime.fromtimestamp(
            int(epoch), timezone.utc
        ).isoformat(timespec="seconds")

    payload = {"meta": meta, "nodes": index_nodes, "edges": edge_list}


    DIST_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # A removed node must not leave a body behind: the browser would happily serve
    # a note the graph no longer has an edge to.
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    for stale in NOTES_DIR.glob("*.json"):
        if stale.stem not in note_files:
            stale.unlink()
    for node_id, body in note_files.items():
        (NOTES_DIR / f"{node_id}.json").write_text(
            json.dumps(body, ensure_ascii=False), encoding="utf-8"
        )

    index_bytes = OUTPUT_FILE.stat().st_size
    body_bytes = sum(
        (NOTES_DIR / f"{node_id}.json").stat().st_size for node_id in note_files
    )
    print(
        f"Built {meta['node_count']} nodes, {meta['edge_count']} edges "
        f"({sum(1 for e in edges if e['explicit'])} typed, "
        f"{sum(1 for e in edges if not e['explicit'])} mentions) -> "
        f"{OUTPUT_FILE.relative_to(ROOT_DIR)} ({index_bytes // 1024}K index, "
        f"{body_bytes // 1024}K across {len(note_files)} bodies in "
        f"{(NOTES_DIR.relative_to(ROOT_DIR))}/)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(build(strict="--strict" in sys.argv[1:]))
