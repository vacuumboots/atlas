"""The prose documents must describe the build that exists.

README.md, course/README.md and web/index.html carry fact slots (`node_count`,
`coverage`, `meta_tag`, ...) rather than hand-written numbers. This test renders
those slots from the fresh artifacts and fails when a document disagrees with
them, so a count cannot go stale quietly the way "31 nodes, 87 edges" did.

Run: python -m unittest discover -s tests -v
"""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable


class DocsMatchBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        subprocess.run(
            [PYTHON, "scripts/build_graph.py", "--strict"], cwd=ROOT, check=True
        )
        subprocess.run([PYTHON, "scripts/build_course.py"], cwd=ROOT, check=True)

    def test_slots_match_the_artifacts(self) -> None:
        result = subprocess.run(
            [PYTHON, "scripts/docs_facts.py", "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode,
            0,
            "documents disagree with the build; run scripts/docs_facts.py --write\n"
            + result.stdout
            + result.stderr,
        )

    def test_every_document_carries_a_slot(self) -> None:
        # A slot deleted to make a gate go green is the failure mode this catches.
        for relative in ("README.md", "course/README.md", "HANDOFF.md", "web/index.html"):
            with self.subTest(document=relative):
                text = (ROOT / relative).read_text(encoding="utf-8")
                self.assertIn("<!-- facts:", text, f"{relative} has no fact slots")


if __name__ == "__main__":
    unittest.main()
