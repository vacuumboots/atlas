#!/usr/bin/env python3
"""Compile course/syllabus.yml against the graph.

The course is content, but it is not free text: every node id is resolved
against dist/graph.json, and every exam answer is asserted against an edge or a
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
GRAPH = ROOT / "dist" / "graph.json"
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
                    "source_count": len(node["sources"]),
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
                    "sources": len(node["sources"]),
                }
            )

        if not raw.get("essay"):
            errors.append(f"{where}: missing essay")

        modules.append(
            {
                "id": module_id,
                "title": raw.get("title", module_id),
                "years": years,
                "types": types,
                "readings": readings,
                "compare": compare,
                "essay_html": render(raw["essay"]) if raw.get("essay") else "",
            }
        )

    exam_raw = course.get("exam") or {}
    questions: list[dict[str, Any]] = []
    asserted = 0

    for raw in exam_raw.get("questions") or []:
        qid = raw.get("id") or "<unnamed>"
        where = f"exam {qid}"
        options = raw.get("options") or []
        answer = raw.get("answer")

        if len(options) < 2:
            errors.append(f"{where}: needs at least two options")
        for node_id in options:
            resolve(node_id, where)
        if answer not in options:
            errors.append(f"{where}: answer '{answer}' is not one of its options")

        assert_edge = raw.get("assert_edge")
        if assert_edge:
            triple = (
                assert_edge.get("source"),
                assert_edge.get("predicate"),
                assert_edge.get("target"),
            )
            if triple not in edges:
                errors.append(
                    f"{where}: answer key claims edge "
                    f"{triple[0]} --{triple[1]}--> {triple[2]}, which the graph does not contain"
                )
            asserted += 1

        assert_type = raw.get("assert_type")
        if assert_type:
            node = by_id.get(assert_type.get("node"))
            if node is None:
                errors.append(f"{where}: assert_type names an unknown node")
            elif node["type"] != assert_type.get("type"):
                errors.append(
                    f"{where}: assert_type expects '{assert_type.get('type')}' "
                    f"but the node is '{node['type']}'"
                )
            asserted += 1

        if not assert_edge and not assert_type:
            warnings.append(f"{where}: answer is not asserted against the graph")

        questions.append(
            {
                "id": qid,
                "prompt": raw.get("prompt", ""),
                "options": [
                    {
                        "id": node_id,
                        "title": (by_id.get(node_id) or {}).get("title", node_id),
                        "type": (by_id.get(node_id) or {}).get("type", ""),
                        "correct": node_id == answer,
                    }
                    for node_id in options
                ],
                "answer": answer,
                "rationale_html": render(raw["rationale"]) if raw.get("rationale") else "",
            }
        )

    if not questions:
        errors.append("exam: no questions defined")

    payload_core = {
        "course": {
            "code": course.get("code", ""),
            "title": course.get("title", ""),
            "subtitle": course.get("subtitle", ""),
            "abstract_html": render(course.get("abstract") or ""),
        },
        "modules": modules,
        "exam": {
            "title": exam_raw.get("title", "Final assessment"),
            "instructions_html": render(exam_raw.get("instructions") or ""),
            "questions": questions,
        },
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
        "question_count": len(questions),
        "asserted_answers": asserted,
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
        f"Compiled {len(modules)} modules, {payload['meta']['reading_count']} readings "
        f"({len(reading_ids)} distinct), {len(questions)} questions "
        f"({asserted} asserted against the graph) -> {OUT.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
