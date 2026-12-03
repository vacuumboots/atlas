"""The filmography ledger and the vault have to agree.

docs/FILMOGRAPHY.md is the list of every credit Nathan Fielder has. A credit row names a
vault id, and the node behind that id must exist. The reverse check is what keeps the ledger
honest as the vault grows: every work note has to be listed, or exempted here with a reason.
"""

from __future__ import annotations

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs" / "FILMOGRAPHY.md"
WORKS = ROOT / "vault" / "03-works"

# Works in the vault that are deliberately not rows in the ledger, with the reason.
EXEMPT = {
    "the-dropout": "not a Fielder credit; in the vault because the course argues with it",
    "inventing-anna": "not a Fielder credit; the lateral comparison the course reads against The Dropout",
    "finding-frances": "the Nathan for You finale, listed under its parent",
    "smokers-allowed": "a Nathan for You segment, listed under its parent",
    "f-for-fake": "not a Fielder credit; lineage text the course reads against",
    "some-kind-of-heaven": "not a Fielder credit; Oppenheim's documentary that brought the two directors together",
    "the-truman-show": "not a Fielder credit; Weir's 1998 fiction, the lineage film the method module reads against",
    "symbiopsychotaxiplasm": "not a Fielder credit; the 1968 lineage film the method module reads against",
    "synecdoche-new-york": "not a Fielder credit; Kaufman's 2008 fiction, the replica film the method module reads against",
    "close-up": "not a Fielder credit; Kiarostami's 1990 lineage film the method module reads against",
    "the-act-of-killing": "not a Fielder credit; Oppenheimer's 2012 reenactment documentary, the lineage film the method module reads against",
    "bad-blood": "not a Fielder credit; the Carreyrou book that precedes every Theranos dramatisation",
    "the-inventor": "not a Fielder credit; Gibney's documentary, the other Theranos film the course reads against",
    "wecrashed": "not a Fielder credit; the 2022 founder drama read against The Dropout",
    "spermworld": "not a Fielder credit; Oppenheim's access documentary, the consent contrast the course reads against",
    "candid-camera": "not a Fielder credit; the 1948 hidden-camera format the consent lineage starts from",
    "an-american-family": "not a Fielder credit; the 1973 series the observation lineage starts from",
    "the-joe-schmo-show": "not a Fielder credit; the 2003 Spike TV hoax the lineage section reads against",
    "borat": "not a Fielder credit; Baron Cohen's 2006 mockumentary, the commercial-scale version of the premise the graph is built on",
}

# Episodes are listed under their series, so the exemption is a pattern rather than a
# growing list of ids: every season of every show will arrive this way.
EXEMPT_PATTERNS = (
    re.compile(r"^rehearsal-s\d{2}e\d{2}-"),  # episodes of The Rehearsal
)

ROW_RE = re.compile(r"^\|\s*([0-9]{4}(?:-[0-9]{4})?(?:-present)?)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|", re.M)


def ledger_rows() -> list[dict[str, str]]:
    text = LEDGER.read_text()
    rows = []
    for year, title, credit, vault_id in ROW_RE.findall(text):
        rows.append(
            {
                "year": year.strip(),
                "title": title.strip(),
                "credit": credit.strip(),
                "id": vault_id.strip(),
            }
        )
    return rows


class FilmographyLedger(unittest.TestCase):
    def test_ledger_parses(self) -> None:
        rows = ledger_rows()
        self.assertGreaterEqual(len(rows), 30, "the ledger lost rows")
        missing = [r["title"] for r in rows if not r["id"]]
        self.assertEqual([], missing, "ledger rows with no vault id")

    def test_every_credit_has_a_note(self) -> None:
        for row in ledger_rows():
            with self.subTest(credit=row["title"], id=row["id"]):
                self.assertTrue(
                    (WORKS / f"{row['id']}.md").is_file(),
                    f"{row['title']} is listed in the ledger with id {row['id']} but "
                    f"vault/03-works/{row['id']}.md does not exist",
                )

    def test_every_note_is_in_the_ledger(self) -> None:
        listed = {r["id"] for r in ledger_rows()}
        for path in sorted(WORKS.glob("*.md")):
            stem = path.stem
            if stem in listed or stem in EXEMPT:
                continue
            if any(pattern.match(stem) for pattern in EXEMPT_PATTERNS):
                continue
            self.fail(
                f"vault/03-works/{stem}.md is not in docs/FILMOGRAPHY.md and is not exempt; "
                f"add the credit row or an EXEMPT entry with a reason"
            )

    def test_no_em_dashes(self) -> None:
        for path in sorted(WORKS.glob("*.md")):
            with self.subTest(file=path.name):
                self.assertNotIn("\u2014", path.read_text(), f"{path.name} contains an em dash")


if __name__ == "__main__":
    unittest.main()
