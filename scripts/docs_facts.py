#!/usr/bin/env python3
"""Keep the prose documents in step with the build.

Every count that appears in README.md, course/README.md or web/index.html is a
claim about the artifacts. Written by hand, those claims go stale silently: the
README said 31 nodes and 87 edges long after the build had 32 and 216, and the
deployed meta description still advertised a seven-module course at twelve.

So the numbers live in slots, and the slots are rendered from `dist/`:

    <!-- facts:node_count -->32<!-- /facts -->

The markers survive the write, so the slot stays reusable. --write fills the
slots; --check exits 1 when one no longer matches, which is what CI runs. A
number in prose outside a slot is not policed: the point is that the load-bearing
ones cannot drift, not that the documents become a template.

Usage:
    python scripts/docs_facts.py --check
    python scripts/docs_facts.py --write
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "dist" / "index.json"
NOTES = ROOT / "dist" / "notes"
COURSE = ROOT / "dist" / "course.json"
VAULT = ROOT / "vault"

TARGETS = (
    ROOT / "README.md",
    ROOT / "course" / "README.md",
    ROOT / "HANDOFF.md",
    ROOT / "web" / "index.html",
)

SLOT = re.compile(
    r"<!-- facts:(?P<name>[a-z0-9_]+) -->.*?<!-- /facts -->",
    re.S,
)


def collect() -> dict[str, str]:
    """Render every fact from the built artifacts. Nothing here is hand-written."""
    for path in (INDEX, COURSE):
        if not path.exists():
            raise FileNotFoundError(f"missing {path.relative_to(ROOT)}; build first")

    graph = json.loads(INDEX.read_text(encoding="utf-8"))
    course = json.loads(COURSE.read_text(encoding="utf-8"))
    gmeta = graph["meta"]
    cmeta = course["meta"]

    typed = sum(1 for edge in graph["edges"] if edge.get("explicit"))
    mentions = len(graph["edges"]) - typed

    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import coverage  # noqa: PLC0415  (local script, imported for two calls)
    finally:
        sys.path.pop(0)
    rows, counts, _, _ = coverage.measure()
    teaching = coverage.teaching_stats(rows, graph, course)

    notes = len(list(VAULT.rglob("*.md")))
    modules = cmeta["module_count"]
    year_min = gmeta["year_min"]
    year_max = gmeta["year_max"]

    if teaching["unreachable"]:
        teaching_line = (
            f"{teaching['taught']} of {teaching['nodes']} nodes are taught and "
            f"{len(teaching['unreachable'])} cannot be reached from a reading"
        )
    elif teaching["taught"] == teaching["nodes"]:
        teaching_line = f"{teaching['nodes']} of {teaching['nodes']} nodes are taught"
    else:
        teaching_line = (
            f"{teaching['taught']} of {teaching['nodes']} nodes are taught; the "
            f"furthest sits {teaching['furthest_hops']} hops from a reading"
        )

    facts = {
        "note_count": str(notes),
        "node_count": str(gmeta["node_count"]),
        "edge_count": str(gmeta["edge_count"]),
        "typed_edges": str(typed),
        "mention_edges": str(mentions),
        "type_count": str(len(gmeta["types"])),
        "predicate_count": str(len(gmeta["predicates"])),
        "era_count": str(len(gmeta["eras"])),
        "year_min": str(year_min),
        "year_max": str(year_max),
        "module_count": str(modules),
        "reading_count": str(cmeta["reading_count"]),
        "distinct_readings": str(cmeta["distinct_reading_count"]),
        "authored_count": str(cmeta["authored_count"]),
        "session_count": str(cmeta["session_count"]),
        "lecture_words": str(cmeta["lecture_words"]),
        "core_items": str(len(rows)),
        "covered": str(counts["covered"]),
        "thin": str(counts["thin"]),
        "missing": str(counts["missing"]),
        # Whole-sentence facts: a paragraph with five numbers is unreadable as
        # five inline slots, so the sentence itself is generated instead.
        "scale": (
            f"{notes} notes, {gmeta['node_count']} nodes, {typed} typed edges, "
            f"{mentions} wikilink mentions, {len(gmeta['types'])} node types, "
            f"{len(gmeta['predicates'])} predicates."
        ),
        "coverage": (
            f"{counts['covered']} covered, {counts['thin']} thin, "
            f"{counts['missing']} missing of {len(rows)} core-checklist items"
        ),
        "teaching_coverage": teaching_line,
        # The index/body split only earns its keep if the index stays small, so the
        # sizes are measured rather than asserted in prose.
        "payload": (
            f"{(INDEX.stat().st_size) // 1024}K index, "
            f"{sum(p.stat().st_size for p in NOTES.glob('*.json')) // 1024}K across "
            f"{len(list(NOTES.glob('*.json')))} note bodies"
        ),
        "build_line": (
            "```\n"
            f"Compiled {modules} modules, {cmeta['reading_count']} readings "
            f"({cmeta['distinct_reading_count']} distinct) -> dist/course.json\n"
            "```"
        ),
        "meta_tag": (
            '<meta name="description" content="'
            + html.escape(
                "A relational map and a "
                f"{modules}-module course on the Nathan Fielder, Elizabeth Holmes and "
                "Amanda Seyfried universe: people, personas, works, mechanisms and "
                f"artifacts, {year_min} to {year_max}.",
                quote=True,
            )
            + '" />'
        ),
    }
    return facts


def render(text: str, facts: dict[str, str], where: str) -> tuple[str, list[str]]:
    """Replace every slot. Returns the new text and the names of slots changed."""
    changed: list[str] = []

    def substitute(match: re.Match[str]) -> str:
        name = match.group("name")
        if name not in facts:
            raise KeyError(f"{where}: unknown fact '{name}'")
        current = match.group(0)
        updated = f"<!-- facts:{name} -->{facts[name]}<!-- /facts -->"
        if current != updated:
            changed.append(name)
        return updated

    return SLOT.sub(substitute, text), changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true", help="fill the slots")
    group.add_argument("--check", action="store_true", help="fail if a slot is stale")
    args = parser.parse_args()

    try:
        facts = collect()
    except FileNotFoundError as error:
        print(error, file=sys.stderr)
        return 2

    stale = 0
    slots = 0
    for path in TARGETS:
        if not path.exists():
            continue
        where = str(path.relative_to(ROOT))
        original = path.read_text(encoding="utf-8")
        found = len(SLOT.findall(original))
        slots += found
        try:
            updated, changed = render(original, facts, where)
        except KeyError as error:
            print(error.args[0], file=sys.stderr)
            return 2
        if not changed:
            continue
        stale += len(changed)
        if args.write:
            path.write_text(updated, encoding="utf-8")
            print(f"{where}: filled {', '.join(sorted(set(changed)))}")
        elif args.check or not args.write:
            print(f"{where}: stale {', '.join(sorted(set(changed)))}", file=sys.stderr)

    if not slots:
        print("no fact slots found in any target", file=sys.stderr)
        return 2

    if args.write:
        print(f"{slots} slots across {len(TARGETS)} documents")
        return 0

    if stale:
        print(
            f"\n{stale} stale fact slot(s). Run `python scripts/docs_facts.py --write`.",
            file=sys.stderr,
        )
        return 1

    print(f"{slots} slots in sync")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
