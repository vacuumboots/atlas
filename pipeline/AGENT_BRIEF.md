# Brief for a content agent

You are adding one node to a public, cited knowledge graph. The graph is the
deliverable; your note is a claim inside it. Everything below is enforceable, and
the build will reject work that ignores it.

Repo: `~/Git/fielder`. Read `SCHEMA.md` and `course/README.md` before writing.

## The loop

1. `python scripts/pipeline.py next` prints the highest-priority open target as JSON.
2. `python scripts/pipeline.py claim <id> --agent <your-name>` before you start.
3. Research. Open every page you intend to cite.
4. Write the note.
5. Wire the edges from the other side too, where they belong.
6. `python scripts/pipeline.py validate` and fix everything it reports.
7. `python scripts/pipeline.py release <id> --status done --note "<path>"`, or
   `--status failed --note "<what blocked you>"`.
8. Report: file path, the URLs you used, and the gate output, verbatim.

## Research rules

- **Never cite a URL you have not opened.** `scripts/check_sources.py` fetches every
  citation in the vault and fails the gate on a dead one. A plausible-looking URL
  that 404s is the most common failure mode of this job.
- **Two independent sources, minimum.** One primary (studio, publisher, broadcaster,
  court record) and one secondary (reputable outlet). Wikipedia is acceptable as
  scaffolding but never as the only source.
- **Prefer the specific page to the homepage.** A show's own episode page beats a
  category index.
- **If the sources do not support the sentence, cut the sentence.** Do not soften it
  into something unfalsifiable and do not leave it as writerly intuition. A shorter
  true note beats a longer interesting one.
- **Disagreement is content.** If two sources conflict, say so in the note and cite
  both. That is more valuable than picking a winner.
- **Check for the node already existing.** `python scripts/pipeline.py status` marks
  targets already in the graph. Do not duplicate a node under a different id.

## Writing rules

- Frontmatter: `title`, `type`, `era`, `year_start`, `year_end` (optional), `summary`
  (one sentence, no hype), `tags` (3 to 6, specific), `edges`, `sources` (2+).
- `type` must match the folder: `01-people/person`, `02-personas/persona`,
  `03-works/work` (or `broadcast-segment`), `04-mechanisms/mechanism`,
  `05-artifacts/artifact`.
- `era` must be an existing id from `SCHEMA.md`. Do not invent one.
- Predicates must come from the allowed list, and must point at nodes that exist.
- Body: `##` sections, 250 to 500 words, plain declaratives. No em dashes. No
  "arguably", no "it is worth noting".
- **Every factual sentence carries an inline citation** in the form
  `([Wikipedia](https://...))`. Interpretive sentences may stand uncited, but if a
  sentence names a date, a credit, a number or an event, it needs a source.
- Wikilinks `[[node-id]]` create `mentions` edges. Use them for the two or three
  connections that matter, not for every noun.

## Gate

`python scripts/pipeline.py validate` runs, in order:

- `build_graph.py --strict`: schema, folder/type, era, edges, broken wikilinks,
  two-way provenance (body citation without a source entry, or a listed source never
  cited, both fail)
- `build_course.py`: every reading in `course/syllabus.yml` still resolves
- `check_sources.py --changed`: every cited URL in the notes you touched answers
  (a full pass is a weekly job once the vault is large; 429 retried, 403 from a
  bot-filtering host treated as blocked rather than dead)
- `unittest discover -s tests`: artifacts, determinism, invariants

Green gate or no commit. If a check is wrong rather than the note, fix the check in
the same change and say so in the report.

**Run gates with the venv interpreter and a clean PYTHONPATH:**

```
env -u PYTHONPATH .venv/bin/python scripts/pipeline.py validate
```

Hermes injects its own Python 3.14 onto `PYTHONPATH`; the project venv is 3.9, so
inheriting it breaks the imports. Dropping `PYTHONPATH` for the call is the fix —
never `pip install` into the venv to satisfy Hermes's interpreter.

## Deepening work

The coverage report will tell you which notes are thin. `kind: deepen` means: take an
existing note from 150 to 250 words up to the checklist bar, without adding a node.

- Read `pipeline/core.yml` for the item's `requires` block. That is the target:
  source count and body length, not a vibe.
- Research properly. The point of deepening is to replace a summary with evidence, so
  expect to add two or three sources and to cut at least one sentence that cannot be
  supported.
- Keep the existing structure unless it is wrong. Deepening is not a rewrite of the
  argument; it is the addition of the specific, checkable detail that makes the
  argument worth reading.
- Add sections only when they earn their keep: a chronology, a production detail, a
  disagreement between sources, a single scene described precisely.
- Stay inside the scope rule. A deeper note is not a credits dump.
- Run `scripts/coverage.py` afterwards and quote the new numbers in your report.

## Lesson work

A second kind of target: `kind: lesson` means writing one module's teaching
material, not adding a node. The module already exists in `course/syllabus.yml`
with a title, an essay, readings and a comparison set. You are adding the parts
that turn a reading guide into a taught module.

What a taught module needs, all of it enforced by `tests/test_artifacts.py`:

- `objectives:` two to four lines, each starting with a verb, each testable.
- `sessions:` at least two. Each has `id`, `title`, `minutes`, `readings`,
  `lecture` and `discussion`.
  - `lecture` is 400 words minimum and is prose, not bullets. It should teach a
    claim about the mechanism, not summarise the reading list.
  - `discussion` is three prompts that can be argued. Never a comprehension
    question, never a yes/no.
  - `readings` are node ids from the graph. They usually overlap the module's
    readings; that is how the map knows what to light for a session.
- `terms:` four to six entries, each a `term` and a `gloss` in one or two
  sentences. These are the words a student must be able to use precisely.
- `assignment:` a `title`, a `prompt`, `length_words`, and at least three
  `criteria`. Criteria must be checkable by a reader, not aspirational.

Rules that matter:

- **No new facts.** Everything you assert must already be in the vault notes for
  this module, or be clearly interpretive. If the notes do not say it, the lecture
  does not teach it.
- **Interpretation is welcome, hedging is not.** "The replica moves responsibility
  from the world to the production" is a claim. "It could be argued that perhaps"
  is not.
- **Keep the three layers distinct.** Subject, counterpart, author. Most bad
  writing about this material collapses them.
- **Cite nothing in the lecture.** The citations live in the notes; the lecture
  points at readings by title. If a sentence needs a citation to be true, it
  belongs in a note first.

After editing, run `.venv/bin/python scripts/build_course.py` and
`.venv/bin/python -m unittest discover -s tests`. Warnings about lecture length,
missing objectives or thin criteria are the bar, not noise: fix them.

## Scope

Producers, directors, performers and writers get `person` nodes. Editors, DPs and
studios do not; they stay as facts inside a work note. A structurally load-bearing
episode may be a `work`. When in doubt, do not add the node: an unearned node costs
more than a missing one, because every claim it carries has to be defended forever.
