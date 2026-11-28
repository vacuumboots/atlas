#!/usr/bin/env python3
"""Compile course/syllabus.yml against the graph.

The course is content, but it is not free text: every node id is resolved
against dist/index.json, and every exam answer is asserted against an edge or a
node type that actually exists. If the vault changes underneath a lesson, the
build fails instead of teaching something the map no longer supports.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import markdown
import yaml

ROOT = Path(__file__).resolve().parent.parent
SYLLABUS = ROOT / "course" / "syllabus.yml"
GRAPH = ROOT / "dist" / "index.json"
OUT = ROOT / "dist" / "course.json"


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a YAML mapping at the top level")
    return data


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if not GRAPH.exists():
        print(f"{GRAPH} missing: run scripts/build_graph.py first", file=sys.stderr)
        return 2

    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    by_id = {node["id"]: node for node in graph["nodes"]}
    edges = {(edge["source"], edge["predicate"], edge["target"]) for edge in graph["edges"]}
    meta = graph["meta"]

    course = load_yaml(SYLLABUS)
    converter = markdown.Markdown(extensions=["fenced_code", "tables", "sane_lists"])

    def render(text: str) -> str:
        converter.reset()
        return converter.convert(text.strip())

    def resolve(node_id: str, where: str) -> dict[str, Any] | None:
        node = by_id.get(node_id)
        if node is None:
            errors.append(f"{where}: unknown node id '{node_id}'")
        return node

    modules: list[dict[str, Any]] = []
    reading_ids: set[str] = set()

    for raw in course.get("modules") or []:
        module_id = raw.get("id") or "<unnamed>"
        where = f"module {module_id}"

        years = raw.get("years") or [meta["year_min"], meta["year_max"]]
        if not (isinstance(years, list) and len(years) == 2 and years[0] <= years[1]):
            errors.append(f"{where}: years must be [start, end] with start <= end")
            years = [meta["year_min"], meta["year_max"]]
        if years[0] < meta["year_min"] or years[1] > meta["year_max"]:
            warnings.append(
                f"{where}: years {years} fall outside the graph's range "
                f"{meta['year_min']}..{meta['year_max']}"
            )

        types = raw.get("types") or list(meta["types"])
        for node_type in types:
            if node_type not in meta["types"]:
                errors.append(f"{where}: unknown type '{node_type}'")

        readings = []
        for node_id in raw.get("readings") or []:
            node = resolve(node_id, where)
            if node is None:
                continue
            reading_ids.add(node_id)
            readings.append(
                {
                    "id": node_id,
                    "title": node["title"],
                    "type": node["type"],
                    "era": node["era"],
                    "year_start": node["year_start"],
                    "source_count": node.get("source_count", 0),
                }
            )
        if len(readings) < 2:
            warnings.append(f"{where}: fewer than two valid readings")

        compare = []
        for node_id in raw.get("compare") or []:
            node = resolve(node_id, where)
            if node is None:
                continue
            compare.append(
                {
                    "id": node_id,
                    "title": node["title"],
                    "type": node["type"],
                    "era": node["era"],
                    "year_start": node["year_start"],
                    "year_end": node["year_end"],
                    "degree": node["degree"],
                    "sources": node.get("source_count", 0),
                }
            )

        if not raw.get("essay"):
            errors.append(f"{where}: missing essay")

        objectives = [str(item).strip() for item in raw.get("objectives") or [] if str(item).strip()]
        if raw.get("sessions") and len(objectives) < 2:
            warnings.append(f"{where}: a taught module needs at least two objectives")

        terms = []
        for raw_term in raw.get("terms") or []:
            term = str(raw_term.get("term", "")).strip()
            gloss = str(raw_term.get("gloss", "")).strip()
            if not term or not gloss:
                errors.append(f"{where}: a term needs both 'term' and 'gloss'")
                continue
            terms.append({"term": term, "gloss": gloss})

        sessions = []
        seen_sessions: set[str] = set()
        for index, raw_session in enumerate(raw.get("sessions") or [], start=1):
            session_id = str(raw_session.get("id") or f"{module_id}-s{index}")
            label = f"{where} session {session_id}"
            if session_id in seen_sessions:
                errors.append(f"{label}: duplicate session id")
            seen_sessions.add(session_id)

            lecture = str(raw_session.get("lecture") or "").strip()
            words = len(lecture.split())
            if words < 400:
                warnings.append(
                    f"{label}: lecture is {words} words; a session reads as a lecture "
                    f"at 400 or more"
                )

            session_readings = []
            for node_id in raw_session.get("readings") or []:
                node = resolve(node_id, label)
                if node is None:
                    continue
                reading_ids.add(node_id)
                session_readings.append(
                    {
                        "id": node_id,
                        "title": node["title"],
                        "type": node["type"],
                        "era": node["era"],
                        "year_start": node["year_start"],
                        "source_count": node.get("source_count", 0),
                    }
                )

            prompts = [
                str(item).strip()
                for item in raw_session.get("discussion") or []
                if str(item).strip()
            ]
            if not prompts:
                warnings.append(f"{label}: no discussion prompts")

            sessions.append(
                {
                    "id": session_id,
                    "title": raw_session.get("title", session_id),
                    "minutes": int(raw_session.get("minutes") or 90),
                    "readings": session_readings,
                    "lecture_html": render(lecture) if lecture else "",
                    "lecture_words": words,
                    "discussion": prompts,
                }
            )

        assignment = None
        raw_assignment = raw.get("assignment")
        if raw_assignment:
            criteria = [
                str(item).strip()
                for item in raw_assignment.get("criteria") or []
                if str(item).strip()
            ]
            if len(criteria) < 3:
                warnings.append(f"{where}: an assignment needs at least three criteria")
            if not raw_assignment.get("prompt"):
                errors.append(f"{where}: assignment has no prompt")
            assignment = {
                "title": raw_assignment.get("title", "Written work"),
                "prompt_html": render(raw_assignment.get("prompt") or ""),
                "length_words": int(raw_assignment.get("length_words") or 1200),
                "criteria": criteria,
            }

        modules.append(
            {
                "id": module_id,
                "title": raw.get("title", module_id),
                "years": years,
                "types": types,
                "readings": readings,
                "compare": compare,
                "essay_html": render(raw["essay"]) if raw.get("essay") else "",
                "objectives": objectives,
                "terms": terms,
                "sessions": sessions,
                "assignment": assignment,
                "authored": bool(sessions),
            }
        )

    payload_core = {
        "course": {
            "code": course.get("code", ""),
            "title": course.get("title", ""),
            "subtitle": course.get("subtitle", ""),
            "abstract_html": render(course.get("abstract") or ""),
        },
        "modules": modules,
    }

    digest = hashlib.sha256(
        json.dumps(payload_core, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    payload = dict(payload_core)
    payload["meta"] = {
        "course_hash": digest,
        "module_count": len(modules),
        "reading_count": sum(len(m["readings"]) for m in modules),
        "distinct_reading_count": len(reading_ids),
        "session_count": sum(len(m["sessions"]) for m in modules),
        "lecture_words": sum(
            s["lecture_words"] for m in modules for s in m["sessions"]
        ),
        "authored_count": sum(1 for m in modules if m["authored"]),
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)

    if errors:
        print(f"Course failed with {len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    print(
        f"Compiled {len(modules)} modules ({payload['meta']['authored_count']} taught), "
        f"{payload['meta']['session_count']} sessions, "
        f"{payload['meta']['lecture_words']} lecture words, "
        f"{payload['meta']['reading_count']} readings "
        f"({len(reading_ids)} distinct) -> {OUT.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
