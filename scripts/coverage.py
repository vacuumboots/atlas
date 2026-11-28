#!/usr/bin/env python3
"""Measure the course against the core checklist.

`pipeline/core.yml` says what the course must cover and how deeply. This script
reports what exists, what is thin, and what is missing, and writes COVERAGE.md so
the gap is a document rather than a feeling.

    python scripts/coverage.py            # report, exit 0 even with gaps
    python scripts/coverage.py --strict   # exit 1 if a core item is not covered

Advisory by default on purpose: a gate that is red from day one gets ignored, and
this one starts almost entirely red.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "pipeline" / "core.yml"
GRAPH = ROOT / "dist" / "index.json"
COURSE = ROOT / "dist" / "course.json"
VAULT = ROOT / "vault"
REPORT = ROOT / "COVERAGE.md"

FRONTMATTER = re.compile(r"\A---\n.*?\n---\n", re.S)
TIER_ORDER = {"core": 0, "important": 1, "lineage": 2}

# How far a node may sit from the nearest module reading and still count as
# teachable. A course is a path through the graph, so a node one click from a
# reading is part of the course; a node nobody can reach by clicking is not
# taught no matter how good its note is. Unlisted nodes get the loosest bar.
TIER_REACH = {"core": 0, "important": 1, "lineage": 3}
DEFAULT_REACH = 3


def note_words(node_id: str) -> int | None:
    for path in VAULT.rglob(f"{node_id}.md"):
        text = path.read_text(encoding="utf-8")
        body = FRONTMATTER.sub("", text)
        return len(body.split())
    return None


def measure() -> tuple[list[dict], dict[str, int], dict, dict]:
    """Return the coverage rows, the status counts, and the loaded artifacts.

    Split out of main() so scripts/docs_facts.py can quote the same numbers the
    report prints, instead of recounting them and disagreeing later. The graph and
    course come back too, so teaching_stats() can run over the same parse.
    """
    for path in (CORE, GRAPH, COURSE):
        if not path.exists():
            raise FileNotFoundError(f"missing {path.relative_to(ROOT)}")

    items = yaml.safe_load(CORE.read_text(encoding="utf-8")) or []
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    course = json.loads(COURSE.read_text(encoding="utf-8"))

    nodes = {node["id"]: node for node in graph["nodes"]}
    module_ids: dict[str, list[str]] = {}
    session_ids: dict[str, list[str]] = {}
    for module in course["modules"]:
        for reading in module["readings"]:
            module_ids.setdefault(reading["id"], []).append(module["id"])
        for session in module.get("sessions", []):
            for reading in session["readings"]:
                session_ids.setdefault(reading["id"], []).append(session["id"])

    rows = []
    for item in items:
        node_id = item["id"]
        need = item.get("requires") or {}
        node = nodes.get(node_id)
        sources = node.get("source_count", 0) if node else 0
        words = note_words(node_id) if node else None
        taught = node_id in module_ids
        in_session = node_id in session_ids

        failures = []
        if not node:
            failures.append("no node")
        if sources < int(need.get("sources", 0)):
            failures.append(f"sources {sources}/{need['sources']}")
        if words is not None and words < int(need.get("note_words", 0)):
            failures.append(f"words {words}/{need['note_words']}")
        if need.get("taught") and not taught:
            failures.append("untaught")
        if need.get("session") and not in_session:
            failures.append("no session")

        if not node:
            status = "missing"
        elif failures:
            status = "thin"
        else:
            status = "covered"

        rows.append(
            {
                "id": node_id,
                "title": item["title"],
                "kind": item["kind"],
                "tier": item["tier"],
                "status": status,
                "sources": sources,
                "need_sources": int(need.get("sources", 0)),
                "words": words,
                "need_words": int(need.get("note_words", 0)),
                "taught": taught,
                "session": in_session,
                "failures": failures,
                "why": " ".join(str(item.get("why", "")).split()),
            }
        )

    rows.sort(key=lambda row: (TIER_ORDER.get(row["tier"], 9), row["id"]))

    counts = {"covered": 0, "thin": 0, "missing": 0}
    for row in rows:
        counts[row["status"]] += 1

    return rows, counts, graph, course


def teaching_stats(rows: list[dict], graph: dict, course: dict) -> dict:
    """Measure teachability: what is read in a module, and what is merely near one.

    The old invariant was "every node is a reading", which is true while the vault
    is smaller than a semester and false the moment someone adds a node the course
    has no room for. The invariant that scales is tiered: a core item must be a
    reading, an important one may be a click away, and anything else has to be
    reachable at all. Distances are undirected hop counts over the typed edge set,
    because a reader can follow an edge in either direction.
    """
    node_ids = {node["id"] for node in graph["nodes"]}
    taught = {
        reading["id"] for module in course["modules"] for reading in module["readings"]
    } & node_ids

    adjacency: dict[str, set[str]] = {}
    for edge in graph["edges"]:
        adjacency.setdefault(edge["source"], set()).add(edge["target"])
        adjacency.setdefault(edge["target"], set()).add(edge["source"])

    distance = {node_id: 0 for node_id in taught}
    queue = deque(taught)
    while queue:
        current = queue.popleft()
        for neighbour in adjacency.get(current, ()):
            if neighbour in distance:
                continue
            distance[neighbour] = distance[current] + 1
            queue.append(neighbour)

    tier_of = {row["id"]: row["tier"] for row in rows}
    unreachable = sorted(node_ids - set(distance))
    too_far = []
    for node_id in sorted(node_ids):
        tier = tier_of.get(node_id)
        limit = TIER_REACH[tier] if tier in TIER_REACH else DEFAULT_REACH
        hops = distance.get(node_id)
        if hops is None:
            too_far.append({"id": node_id, "tier": tier, "hops": None, "limit": limit})
        elif hops > limit:
            too_far.append({"id": node_id, "tier": tier, "hops": hops, "limit": limit})

    return {
        "nodes": len(node_ids),
        "taught": len(taught),
        "unlisted": sorted(node_ids - set(tier_of)),
        "unreachable": unreachable,
        "too_far": too_far,
        "furthest_hops": max(distance.values(), default=0),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="fail on core gaps")
    args = parser.parse_args()

    try:
        rows, counts, graph, course = measure()
    except FileNotFoundError as error:
        print(error, file=sys.stderr)
        return 2

    teaching = teaching_stats(rows, graph, course)

    lines = [
        "# Coverage",
        "",
        "Generated by `scripts/coverage.py` from `pipeline/core.yml` and the built",
        "artifacts. Do not edit by hand; edit the checklist.",
        "",
        f"{counts['covered']} covered, {counts['thin']} thin, {counts['missing']} missing "
        f"of {len(rows)} core-checklist items.",
        "",
        "## Teaching",
        "",
        f"{teaching['taught']} of {teaching['nodes']} nodes are readings in a module. "
        "A core item must be one; an important item may be one click away; anything "
        "else has to be reachable at all. Hop counts are undirected over the typed edges.",
        "",
    ]
    if teaching["unlisted"]:
        lines.append(
            f"- Not on the checklist ({len(teaching['unlisted'])}): "
            + ", ".join(f"`{node_id}`" for node_id in teaching["unlisted"])
        )
    if teaching["unreachable"]:
        lines.append(
            f"- Unreachable from any reading ({len(teaching['unreachable'])}): "
            + ", ".join(f"`{node_id}`" for node_id in teaching["unreachable"])
        )
    if teaching["too_far"]:
        lines.append("- Outside its tier's reach:")
        for item in teaching["too_far"]:
            hops = "unreachable" if item["hops"] is None else f"{item['hops']} hops"
            lines.append(
                f"  - `{item['id']}` ({item['tier'] or 'unlisted'}): "
                f"{hops}, limit {item['limit']}"
            )
    if not (teaching["unreachable"] or teaching["too_far"]):
        lines.append(
            f"- Every node can be reached from a reading; the furthest is "
            f"{teaching['furthest_hops']} hop(s) away."
        )
    lines.append("")
    for tier in ("core", "important", "lineage"):
        tier_rows = [row for row in rows if row["tier"] == tier]
        if not tier_rows:
            continue
        lines.append(f"## {tier.capitalize()} ({sum(1 for r in tier_rows if r['status'] == 'covered')}/{len(tier_rows)} covered)")
        lines.append("")
        lines.append("| item | status | sources | words | taught | session | gap |")
        lines.append("| :--- | :--- | ---: | ---: | :--- | :--- | :--- |")
        for row in tier_rows:
            words = "n/a" if row["words"] is None else str(row["words"])
            lines.append(
                f"| `{row['id']}` | {row['status']} | {row['sources']}/{row['need_sources']} "
                f"| {words}/{row['need_words']} | {'yes' if row['taught'] else 'no'} "
                f"| {'yes' if row['session'] else 'no'} | {', '.join(row['failures']) or ''} |"
            )
        lines.append("")

    gaps = [row for row in rows if row["status"] != "covered"]
    if gaps:
        lines.append("## Why each gap matters")
        lines.append("")
        for row in gaps:
            lines.append(f"- **{row['title']}** (`{row['id']}`, {row['status']}): {row['why']}")
        lines.append("")

    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(
        f"{counts['covered']} covered, {counts['thin']} thin, {counts['missing']} missing "
        f"of {len(rows)} -> {REPORT.relative_to(ROOT)}"
    )
    print(
        f"{teaching['taught']}/{teaching['nodes']} nodes taught; furthest "
        f"{teaching['furthest_hops']} hop(s) from a reading"
    )
    for item in teaching["too_far"]:
        hops = "unreachable" if item["hops"] is None else f"{item['hops']} hops"
        print(
            f"  reach     {item['tier'] or 'unlisted':9} {item['id']:32} "
            f"{hops}, limit {item['limit']}"
        )
    for row in rows:
        if row["status"] != "covered":
            print(f"  {row['status']:8} {row['tier']:9} {row['id']:32} {', '.join(row['failures'])}")

    if args.strict:
        blocking = [row for row in rows if row["tier"] == "core" and row["status"] != "covered"]
        if blocking:
            print(f"\n{len(blocking)} core item(s) not covered", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
