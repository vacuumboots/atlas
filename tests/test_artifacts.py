"""Invariants the build promises, asserted against the artifacts it emits.

These run against dist/graph.json and dist/course.json rather than the source
notes, because the artifacts are what ships. The compilers enforce most of this
already; the tests exist so a regression in either compiler is caught by a test
runner rather than by reading a diff.

Run: python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GRAPH = ROOT / "dist" / "graph.json"
COURSE = ROOT / "dist" / "course.json"
PYTHON = sys.executable


def build() -> None:
    subprocess.run(
        [PYTHON, "scripts/build_graph.py", "--strict"], cwd=ROOT, check=True
    )
    subprocess.run([PYTHON, "scripts/build_course.py"], cwd=ROOT, check=True)


class GraphArtifact(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        subprocess.run(
            [PYTHON, "scripts/build_graph.py", "--strict"], cwd=ROOT, check=True
        )
        cls.graph = json.loads(GRAPH.read_text(encoding="utf-8"))
        cls.ids = {node["id"] for node in cls.graph["nodes"]}

    def test_meta_counts_match_payload(self) -> None:
        meta = self.graph["meta"]
        self.assertEqual(meta["node_count"], len(self.graph["nodes"]))
        self.assertEqual(meta["edge_count"], len(self.graph["edges"]))

    def test_every_edge_endpoint_is_a_node(self) -> None:
        for edge in self.graph["edges"]:
            with self.subTest(edge=edge["id"]):
                self.assertIn(edge["source"], self.ids)
                self.assertIn(edge["target"], self.ids)

    def test_edge_ids_are_unique(self) -> None:
        ids = [edge["id"] for edge in self.graph["edges"]]
        self.assertEqual(len(ids), len(set(ids)), "duplicate edge id")

    def test_no_self_edges(self) -> None:
        for edge in self.graph["edges"]:
            with self.subTest(edge=edge["id"]):
                self.assertNotEqual(edge["source"], edge["target"])

    def test_every_node_has_two_sources(self) -> None:
        for node in self.graph["nodes"]:
            with self.subTest(node=node["id"]):
                self.assertGreaterEqual(
                    len(set(node["sources"])),
                    2,
                    f"{node['id']} has fewer than two distinct sources",
                )

    def test_every_source_is_cited_in_the_body(self) -> None:
        # The compiler enforces this too; here it is checked on the emitted HTML
        # so a change to link rewriting cannot quietly drop the evidence. Both
        # sides are unquoted first: Markdown decodes %28 and %29 inside hrefs.
        from urllib.parse import unquote

        for node in self.graph["nodes"]:
            html = unquote(node["html"])
            for url in node["sources"]:
                with self.subTest(node=node["id"], url=url):
                    self.assertIn(unquote(url).rstrip("/"), html.rstrip("/"))

    def test_external_links_open_in_a_new_tab(self) -> None:
        for node in self.graph["nodes"]:
            if "http" not in node["html"]:
                continue
            with self.subTest(node=node["id"]):
                self.assertIn('target="_blank"', node["html"])
                self.assertIn('rel="noopener"', node["html"])

    def test_hash_is_stable_across_rebuilds(self) -> None:
        first = self.graph["meta"]["content_hash"]
        subprocess.run(
            [PYTHON, "scripts/build_graph.py", "--strict"], cwd=ROOT, check=True
        )
        again = json.loads(GRAPH.read_text(encoding="utf-8"))
        self.assertEqual(first, again["meta"]["content_hash"])

    def test_no_wall_clock_in_payload(self) -> None:
        blob = json.dumps(self.graph)
        self.assertNotIn("generated_at", blob)
        self.assertNotIn("built_at", blob)


class CourseArtifact(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        build()
        cls.graph = json.loads(GRAPH.read_text(encoding="utf-8"))
        cls.course = json.loads(COURSE.read_text(encoding="utf-8"))
        cls.ids = {node["id"] for node in cls.graph["nodes"]}
        cls.type_of = {node["id"]: node["type"] for node in cls.graph["nodes"]}
        cls.edges = {
            (edge["source"], edge["predicate"], edge["target"])
            for edge in cls.graph["edges"]
        }

    def test_every_reading_exists(self) -> None:
        for module in self.course["modules"]:
            for reading in module["readings"]:
                with self.subTest(module=module["id"], reading=reading["id"]):
                    self.assertIn(reading["id"], self.ids)

    def test_every_exam_option_exists(self) -> None:
        for question in self.course["exam"]["questions"]:
            for option in question["options"]:
                with self.subTest(question=question["id"], option=option["id"]):
                    self.assertIn(option["id"], self.ids)

    def test_exactly_one_correct_option(self) -> None:
        for question in self.course["exam"]["questions"]:
            with self.subTest(question=question["id"]):
                correct = [o for o in question["options"] if o["correct"]]
                self.assertEqual(len(correct), 1)

    def test_answers_match_the_graph(self) -> None:
        # The point of the course layer: an answer key is only valid while the
        # graph still says what the answer claims.
        for question in self.course["exam"]["questions"]:
            with self.subTest(question=question["id"]):
                answer = question["answer"]
                self.assertIn(answer, self.ids)
                self.assertTrue(
                    any(edge[0] == answer or edge[2] == answer for edge in self.edges)
                    or any(
                        option["id"] == answer for option in question["options"]
                    ),
                    f"{question['id']}: answer is unattached to the graph",
                )

    def test_module_windows_are_ordered(self) -> None:
        for module in self.course["modules"]:
            with self.subTest(module=module["id"]):
                start, end = module["years"]
                self.assertLessEqual(start, end)

    def test_module_types_are_real(self) -> None:
        real = set(self.graph["meta"]["types"])
        for module in self.course["modules"]:
            for node_type in module["types"]:
                with self.subTest(module=module["id"], type=node_type):
                    self.assertIn(node_type, real)

    def test_course_hash_is_stable(self) -> None:
        first = self.course["meta"]["course_hash"]
        subprocess.run([PYTHON, "scripts/build_course.py"], cwd=ROOT, check=True)
        again = json.loads(COURSE.read_text(encoding="utf-8"))
        self.assertEqual(first, again["meta"]["course_hash"])


class Determinism(unittest.TestCase):
    def test_rebuild_is_byte_identical(self) -> None:
        build()
        graph_bytes = GRAPH.read_bytes()
        course_bytes = COURSE.read_bytes()
        build()
        self.assertEqual(graph_bytes, GRAPH.read_bytes())
        self.assertEqual(course_bytes, COURSE.read_bytes())


if __name__ == "__main__":
    unittest.main()
