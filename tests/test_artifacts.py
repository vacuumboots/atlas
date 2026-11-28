"""Invariants the build promises, asserted against the artifacts it emits.

These run against dist/index.json, dist/notes/ and dist/course.json rather than the source
notes, because the artifacts are what ships. The compilers enforce most of this
already; the tests exist so a regression in either compiler is caught by a test
runner rather than by reading a diff.

Run: python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "dist" / "index.json"
NOTES = ROOT / "dist" / "notes"
COURSE = ROOT / "dist" / "course.json"
PYTHON = sys.executable


def note_body(node_id: str) -> dict:
    return json.loads((NOTES / f"{node_id}.json").read_text(encoding="utf-8"))


def build() -> None:
    subprocess.run(
        [PYTHON, "scripts/build_graph.py", "--strict"], cwd=ROOT, check=True
    )
    subprocess.run([PYTHON, "scripts/build_course.py"], cwd=ROOT, check=True)


def teaching_stats() -> dict:
    """Run the coverage measurement over the current artifacts.

    The local scripts/ directory is prepended for the import because a module
    called `coverage` collides with the PyPI package of the same name, and the
    local one has to win.
    """
    scripts = str(ROOT / "scripts")
    sys.path.insert(0, scripts)
    try:
        import coverage as coverage_script  # noqa: PLC0415  # type: ignore[import-not-found]
    finally:
        sys.path.pop(0)
    rows, _, graph, course = coverage_script.measure()
    return coverage_script.teaching_stats(rows, graph, course)


class GraphArtifact(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        subprocess.run(
            [PYTHON, "scripts/build_graph.py", "--strict"], cwd=ROOT, check=True
        )
        cls.graph = json.loads(INDEX.read_text(encoding="utf-8"))
        cls.ids = {node["id"] for node in cls.graph["nodes"]}

    def test_meta_counts_match_payload(self) -> None:
        meta = self.graph["meta"]
        self.assertEqual(meta["node_count"], len(self.graph["nodes"]))
        self.assertEqual(meta["edge_count"], len(self.graph["edges"]))

    def test_index_carries_no_bodies(self) -> None:
        # The whole point of the split: a regression that inlines the rendered HTML
        # or the source list back into the index puts the payload back to tens of
        # megabytes at scale, and nothing else in the build would notice.
        for node in self.graph["nodes"]:
            with self.subTest(node=node["id"]):
                self.assertNotIn("html", node)
                self.assertNotIn("sources", node)
                self.assertNotIn("source_path", node)
                self.assertIsInstance(node["source_count"], int)

    def test_every_node_has_a_body_file(self) -> None:
        for node in self.graph["nodes"]:
            with self.subTest(node=node["id"]):
                body = note_body(node["id"])
                self.assertEqual(body["id"], node["id"])
                self.assertIn("<p>", body["html"])
                self.assertEqual(len(body["sources"]), node["source_count"])

    def test_no_orphan_body_files(self) -> None:
        # A removed node must not leave its prose behind on the deployed host.
        on_disk = {path.stem for path in NOTES.glob("*.json")}
        self.assertEqual(sorted(on_disk - self.ids), [])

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

    def test_positions_are_precomputed(self) -> None:
        # The browser draws what the build placed. If a node arrives without a
        # position the page has to fall back to solving physics, which is the thing
        # this artifact exists to stop.
        self.assertEqual(self.graph["meta"]["layout"], "precomputed")
        for node in self.graph["nodes"]:
            with self.subTest(node=node["id"]):
                self.assertIsInstance(node["x"], (int, float))
                self.assertIsInstance(node["y"], (int, float))

    def test_positions_are_spread_out(self) -> None:
        # A layout that stacks nodes is worse than no layout: two notes on one
        # point are one note as far as a reader is concerned.
        points = [(node["id"], node["x"], node["y"]) for node in self.graph["nodes"]]
        closest = None
        for index, (left_id, left_x, left_y) in enumerate(points):
            for right_id, right_x, right_y in points[index + 1 :]:
                distance = math.hypot(left_x - right_x, left_y - right_y)
                if closest is None or distance < closest[0]:
                    closest = (distance, left_id, right_id)
        assert closest is not None
        self.assertGreater(closest[0], 30, f"{closest[1]} and {closest[2]} collide")

    def test_every_node_has_two_sources(self) -> None:
        # A cameo note is two hundred words about ninety seconds of screen time and
        # there is often exactly one page that records the role. Demanding a second
        # source there buys a padded citation, not evidence, so the rule allows one
        # for a note tagged `cameo` under 320 words of body. The build's own warning
        # applies the same exemption, which is why both places say it.
        for node in self.graph["nodes"]:
            body = note_body(node["id"])
            words = len(body["html"].split())
            cameo = "cameo" in (node.get("tags") or []) and words < 320
            with self.subTest(node=node["id"]):
                if cameo:
                    self.assertGreaterEqual(len(set(body["sources"])), 1)
                    continue
                self.assertGreaterEqual(
                    len(set(body["sources"])),
                    2,
                    f"{node['id']} has fewer than two distinct sources",
                )

    def test_every_source_is_cited_in_the_body(self) -> None:
        # The compiler enforces this too; here it is checked on the emitted HTML
        # so a change to link rewriting cannot quietly drop the evidence. Both
        # sides are unquoted first: Markdown decodes %28 and %29 inside hrefs.
        from urllib.parse import unquote

        import html as html_module

        def normalise(text: str) -> str:
            # Markdown writes & as &amp; in hrefs, so a citation with a query string
            # would never match its own source list. Both sides get the same
            # treatment: percent-decoded, entity-decoded, no trailing slash.
            return unquote(html_module.unescape(text)).rstrip("/")

        for node in self.graph["nodes"]:
            body = note_body(node["id"])
            html = normalise(body["html"])
            for url in body["sources"]:
                with self.subTest(node=node["id"], url=url):
                    self.assertIn(normalise(url), html)

    def test_external_links_open_in_a_new_tab(self) -> None:
        for node in self.graph["nodes"]:
            html = note_body(node["id"])["html"]
            if "http" not in html:
                continue
            with self.subTest(node=node["id"]):
                self.assertIn('target="_blank"', html)
                self.assertIn('rel="noopener"', html)

    def test_hash_is_stable_across_rebuilds(self) -> None:
        first = self.graph["meta"]["content_hash"]
        subprocess.run(
            [PYTHON, "scripts/build_graph.py", "--strict"], cwd=ROOT, check=True
        )
        again = json.loads(INDEX.read_text(encoding="utf-8"))
        self.assertEqual(first, again["meta"]["content_hash"])

    def test_hash_covers_the_bodies(self) -> None:
        # The index can be unchanged while a note's prose is rewritten, so the hash
        # has to cover the bodies too. Recomputed here from the artifacts, which
        # pins the definition: index nodes, edges, and every body's HTML.
        import hashlib

        payload = {
            "nodes": self.graph["nodes"],
            "edges": self.graph["edges"],
            "notes": [
                [node_id, note_body(node_id)["html"]] for node_id in sorted(self.ids)
            ],
        }
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        self.assertEqual(digest, self.graph["meta"]["content_hash"])

    def test_no_wall_clock_in_payload(self) -> None:
        blob = json.dumps(self.graph)
        self.assertNotIn("generated_at", blob)
        self.assertNotIn("built_at", blob)


class CourseArtifact(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        build()
        cls.graph = json.loads(INDEX.read_text(encoding="utf-8"))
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

    def test_module_types_cover_their_readings(self) -> None:
        # The map filters by type before it exempts readings from the year window,
        # so a reading whose type is missing from `types` silently disappears.
        for module in self.course["modules"]:
            for reading in module["readings"]:
                with self.subTest(module=module["id"], reading=reading["id"]):
                    self.assertIn(
                        reading["type"],
                        module["types"],
                        f"{reading['id']} is a {reading['type']} but the module "
                        f"does not filter for that type",
                    )

    def test_core_items_are_taught_and_the_rest_are_reachable(self) -> None:
        # "Every node is taught" holds only while the vault is smaller than a
        # semester, so the assertion that survives growth is tiered: a core item
        # is a reading, an important one may be one click away, and everything
        # else must be reachable from a reading at all. A note nobody can click
        # to is not taught, however good it is.
        stats = teaching_stats()
        self.assertGreater(stats["taught"], 0, "no node is a reading")
        self.assertEqual(stats["unreachable"], [], "nodes no reader can reach")
        offenders = [
            f"{item['id']} ({item['tier'] or 'unlisted'}): "
            + ("unreachable" if item["hops"] is None else f"{item['hops']} hop(s)")
            + f", limit {item['limit']}"
            for item in stats["too_far"]
        ]
        self.assertEqual(offenders, [], "nodes beyond their tier's reach of a reading")

    def test_authored_modules_meet_the_teaching_bar(self) -> None:
        # An "authored" module is one with sessions. If it claims to be taught,
        # it has to carry the parts a taught module needs, or the label is a lie.
        for module in self.course["modules"]:
            if not module["authored"]:
                continue
            with self.subTest(module=module["id"]):
                self.assertGreaterEqual(len(module["objectives"]), 2)
                self.assertGreaterEqual(len(module["sessions"]), 1)
                self.assertTrue(module["assignment"], "no written work")
                self.assertGreaterEqual(len(module["assignment"]["criteria"]), 3)
                for session in module["sessions"]:
                    self.assertGreaterEqual(
                        session["lecture_words"], 400, f"{session['id']}: thin lecture"
                    )
                    self.assertGreaterEqual(
                        len(session["discussion"]), 1, f"{session['id']}: no seminar"
                    )

    def test_at_least_one_module_is_fully_written(self) -> None:
        self.assertGreaterEqual(self.course["meta"]["authored_count"], 1)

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
        def snapshot() -> tuple[bytes, bytes, bytes]:
            bodies = b"".join(
                path.name.encode() + path.read_bytes()
                for path in sorted(NOTES.glob("*.json"))
            )
            return INDEX.read_bytes(), COURSE.read_bytes(), bodies

        build()
        first_index, first_course, first_bodies = snapshot()
        build()
        index_bytes, course_bytes, bodies = snapshot()
        self.assertEqual(first_index, index_bytes)
        self.assertEqual(first_course, course_bytes)
        self.assertEqual(first_bodies, bodies)


if __name__ == "__main__":
    unittest.main()
