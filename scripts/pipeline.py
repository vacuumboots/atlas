#!/usr/bin/env python3
"""Queue operations for the content pipeline.

An agent does the research and writing; this script owns the bookkeeping and the
gate. Keeping the gate in one place is the point: an agent that grades its own work
will pass itself.

    python scripts/pipeline.py status
    python scripts/pipeline.py next
    python scripts/pipeline.py claim <id> --agent hermes-mac
    python scripts/pipeline.py release <id> --status done --note "vault/03-works/x.md"
    python scripts/pipeline.py validate
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BACKLOG = ROOT / "pipeline" / "backlog.yml"
STATE = ROOT / "pipeline" / "state.json"


def load_backlog() -> list[dict]:
    with BACKLOG.open(encoding="utf-8") as handle:
        items = yaml.safe_load(handle) or []
    if not isinstance(items, list):
        raise SystemExit(f"{BACKLOG}: expected a YAML list")
    seen = set()
    for item in items:
        for key in ("id", "title", "why"):
            if not item.get(key):
                raise SystemExit(f"{BACKLOG}: {item.get('id', '?')} is missing '{key}'")
        kind = item.get("kind")
        if kind == "lesson":
            if not item.get("module"):
                raise SystemExit(f"{BACKLOG}: lesson '{item['id']}' needs a 'module'")
        elif kind == "deepen":
            if not item.get("target"):
                raise SystemExit(f"{BACKLOG}: deepen '{item['id']}' needs a 'target'")
        else:
            for key in ("type", "era", "strategy"):
                if not item.get(key):
                    raise SystemExit(
                        f"{BACKLOG}: {item.get('id', '?')} is missing '{key}'"
                    )
        if item["id"] in seen:
            raise SystemExit(f"{BACKLOG}: duplicate id '{item['id']}'")
        seen.add(item["id"])
    return items


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"targets": {}}


def save_state(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def node_ids() -> set[str]:
    graph = ROOT / "dist" / "graph.json"
    if not graph.exists():
        return set()
    data = json.loads(graph.read_text(encoding="utf-8"))
    return {node["id"] for node in data["nodes"]}


def cmd_status(_args: argparse.Namespace) -> int:
    backlog = load_backlog()
    state = load_state()["targets"]
    existing = node_ids()
    for item in backlog:
        entry = state.get(item["id"], {})
        status = entry.get("status", "open")
        if item["id"] in existing:
            status = "already-in-graph"
        line = f"{status:15} {item['strategy']:14} {item['id']}"
        if entry.get("agent"):
            line += f"  ({entry['agent']})"
        print(line)
    counts = {}
    for item in backlog:
        status = state.get(item["id"], {}).get("status", "open")
        if item["id"] in existing:
            status = "already-in-graph"
        counts[status] = counts.get(status, 0) + 1
    print("\n" + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    backlog = load_backlog()
    state = load_state()["targets"]
    existing = node_ids()
    # Deepening first: the coverage report says the notes, not the lessons, are the
    # bottleneck. A lesson written on a 200-word note teaches a summary.
    order = {
        "deepen": 0,
        "gap": 1,
        "decomposition": 2,
        "crew-bridge": 3,
        "lineage": 4,
        "lesson": 5,
    }
    candidates = [
        item
        for item in backlog
        if item["id"] not in existing
        and state.get(item["id"], {}).get("status", "open") == "open"
    ]
    if not candidates:
        print("backlog empty: every target is claimed, done, or already in the graph")
        return 1
    candidates.sort(
        key=lambda item: (
            order.get(item["strategy"], 9),
            int(item.get("priority") or 99),
            item["id"],
        )
    )
    target = candidates[0]
    if args.claim:
        state[target["id"]] = {
            "status": "claimed",
            "agent": args.agent or "unknown",
            "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        save_state({"targets": state})
    print(json.dumps(target, indent=2, ensure_ascii=False))
    return 0


def cmd_claim(args: argparse.Namespace) -> int:
    backlog = {item["id"]: item for item in load_backlog()}
    if args.id not in backlog:
        print(f"unknown target '{args.id}'", file=sys.stderr)
        return 2
    state = load_state()
    current = state["targets"].get(args.id, {})
    if current.get("status") == "claimed" and not args.force:
        print(
            f"'{args.id}' is already claimed by {current.get('agent')}; "
            f"pass --force to take it over",
            file=sys.stderr,
        )
        return 1
    state["targets"][args.id] = {
        "status": "claimed",
        "agent": args.agent,
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    save_state(state)
    print(f"claimed {args.id} for {args.agent}")
    return 0


def cmd_release(args: argparse.Namespace) -> int:
    state = load_state()
    if args.id not in state["targets"] and args.status != "open":
        print(f"'{args.id}' was never claimed", file=sys.stderr)
        return 1
    state["targets"][args.id] = {
        "status": args.status,
        "agent": state["targets"].get(args.id, {}).get("agent", "unknown"),
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": args.note or "",
    }
    save_state(state)
    print(f"{args.id}: {args.status}" + (f" ({args.note})" if args.note else ""))
    return 0


def run(label: str, command: list[str]) -> bool:
    print(f"\n== {label} ==")
    result = subprocess.run(command, cwd=ROOT)
    return result.returncode == 0


def cmd_validate(args: argparse.Namespace) -> int:
    checks = [
        ("graph", [sys.executable, "scripts/build_graph.py", "--strict"]),
        ("course", [sys.executable, "scripts/build_course.py"]),
        ("sources", [sys.executable, "scripts/check_sources.py"] + (["--refresh"] if args.refresh else [])),
        # Advisory: the checklist starts red, and a gate that is red from day one
        # gets ignored. It reports, it does not block.
        ("coverage", [sys.executable, "scripts/coverage.py"]),
        ("tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests"]),
    ]
    results = [(label, run(label, cmd)) for label, cmd in checks]
    failed = [label for label, ok in results if not ok]
    print("\n" + ("GATE PASSED" if not failed else f"GATE FAILED: {', '.join(failed)}"))
    return 0 if not failed else 1


def write_set(item: dict) -> str:
    """The file a target will write. Used to keep a parallel batch collision-free.

    Children never edit notes other than their own target, so one target is one
    file, except a lesson, which edits the shared syllabus.
    """
    if item.get("kind") == "lesson":
        return "course/syllabus.yml"
    if item.get("kind") == "deepen":
        return f"vault/{item['target']}.md"
    return f"vault/{item['id']}.md"


def cmd_batch(args: argparse.Namespace) -> int:
    backlog = load_backlog()
    state = load_state()["targets"]
    existing = node_ids()
    order = {
        "deepen": 0,
        "gap": 1,
        "decomposition": 2,
        "crew-bridge": 3,
        "lineage": 4,
        "lesson": 5,
    }
    candidates = [
        item
        for item in backlog
        if item["id"] not in existing
        and state.get(item["id"], {}).get("status", "open") == "open"
    ]
    candidates.sort(
        key=lambda item: (
            order.get(item["strategy"], 9),
            int(item.get("priority") or 99),
            item["id"],
        )
    )

    chosen: list[dict] = []
    used: set[str] = set()
    for item in candidates:
        key = write_set(item)
        if key in used:
            continue
        used.add(key)
        chosen.append(item)
        if len(chosen) >= args.n:
            break

    if not chosen:
        print("no open targets", file=sys.stderr)
        return 1

    if args.claim:
        for item in chosen:
            state[item["id"]] = {
                "status": "claimed",
                "agent": args.agent,
                "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        save_state({"targets": state})

    print(json.dumps(chosen, indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    status = sub.add_parser("status", help="list targets and their state")
    status.set_defaults(func=cmd_status)

    nxt = sub.add_parser("next", help="print the highest-priority open target")
    nxt.add_argument("--claim", action="store_true", help="mark it claimed in one step")
    nxt.add_argument("--agent", default="hermes")
    nxt.set_defaults(func=cmd_next)

    claim = sub.add_parser("claim", help="claim a specific target")
    claim.add_argument("id")
    claim.add_argument("--agent", default="hermes")
    claim.add_argument("--force", action="store_true")
    claim.set_defaults(func=cmd_claim)

    release = sub.add_parser("release", help="record the outcome of a target")
    release.add_argument("id")
    release.add_argument("--status", choices=["open", "done", "failed"], required=True)
    release.add_argument("--note", default="")
    release.set_defaults(func=cmd_release)

    validate = sub.add_parser("validate", help="run the full gate")
    validate.add_argument("--refresh", action="store_true", help="re-fetch every source URL")
    validate.set_defaults(func=cmd_validate)

    batch = sub.add_parser(
        "batch", help="print N targets whose write sets do not collide"
    )
    batch.add_argument("n", nargs="?", type=int, default=3)
    batch.add_argument("--claim", action="store_true")
    batch.add_argument("--agent", default="hermes")
    batch.set_defaults(func=cmd_batch)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
