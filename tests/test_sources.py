"""The source checker has to stay cheap as the vault grows.

A full pass over a few thousand notes is thousands of requests, so `--changed` only
checks the notes whose text moved since the last run. That selection is the part
worth testing: it is what keeps the gate affordable, and getting it wrong either
re-fetches everything or silently skips a note whose citations were edited.

Run: python -m unittest discover -s tests -v
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_sources  # noqa: E402  # type: ignore[import-not-found]


class EditedSinceLastRun(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.state = self.dir / "state.json"
        self.first = self.dir / "one.md"
        self.second = self.dir / "two.md"
        self.first.write_text("cites https://example.com/a\n", encoding="utf-8")
        self.second.write_text("cites https://example.com/b\n", encoding="utf-8")
        self.paths = [self.first, self.second]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_first_run_returns_every_note(self) -> None:
        self.assertEqual(check_sources.edited_since_last_run(self.paths, self.state), self.paths)

    def test_second_run_returns_nothing(self) -> None:
        check_sources.edited_since_last_run(self.paths, self.state)
        self.assertEqual(check_sources.edited_since_last_run(self.paths, self.state), [])

    def test_only_the_edited_note_is_returned(self) -> None:
        check_sources.edited_since_last_run(self.paths, self.state)
        self.second.write_text("cites https://example.com/c\n", encoding="utf-8")
        self.assertEqual(
            check_sources.edited_since_last_run(self.paths, self.state), [self.second]
        )

    def test_a_new_note_counts_as_edited(self) -> None:
        check_sources.edited_since_last_run(self.paths, self.state)
        third = self.dir / "three.md"
        third.write_text("cites https://example.com/d\n", encoding="utf-8")
        self.assertEqual(
            check_sources.edited_since_last_run(self.paths + [third], self.state), [third]
        )

    def test_a_corrupt_state_file_does_not_crash(self) -> None:
        self.state.write_text("{not json", encoding="utf-8")
        self.assertEqual(
            check_sources.edited_since_last_run(self.paths, self.state), self.paths
        )


if __name__ == "__main__":
    unittest.main()
