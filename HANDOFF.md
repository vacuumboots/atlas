# Handoff

State of the project at the end of the build session, 2026-11-27.

## Session start

Read these three before touching anything:

1. `COVERAGE.md` for what is covered well, thin, or missing. It is generated from
   `pipeline/core.yml`; regenerate with `scripts/coverage.py`.
2. `pipeline/PARALLEL.md` for how to run three targets at once. The short version:
   `scripts/pipeline.py batch 3`, dispatch one agent per target, gate once at the end.
3. `pipeline/backlog.yml` status: `scripts/pipeline.py status`.

The weekly-cadence question is settled: cron `8e157c86aef9` runs every 2 hours, one
target, delivering locally (failures still reach chat).

## What works

- **Live at https://atlas.returnspace.net**, deployed 2026-11-27 without root. The
  build is at `/srv/returnspace/atlas` on the droplet, mounted into the caddy
  container at `/srv/atlas`; the cache headers and TLS are in place.
- **Provenance is enforced.** Every note carries two or more sources and every factual
  claim carries an inline citation, checked during the pass. The compiler fails a body
  link that is missing from the frontmatter and warns on a listed source that is never
  cited.
- `vault/` holds <!-- facts:note_count -->91<!-- /facts --> notes, all edges resolving, compiled without errors or warnings.
- `dist/index.json` builds in about 0.2 seconds: <!-- facts:node_count -->91<!-- /facts --> nodes,
  <!-- facts:typed_edges -->200<!-- /facts --> typed edges, <!-- facts:mention_edges -->280<!-- /facts --> wikilink mentions.
  Note bodies ship separately (<!-- facts:payload -->155K index, 637K across 91 note bodies<!-- /facts -->),
  fetched one at a time when a note is opened.
- **The course has <!-- facts:module_count -->12<!-- /facts --> modules** and <!-- facts:reading_count -->106<!-- /facts --> readings,
  <!-- facts:authored_count -->12<!-- /facts --> of them taught with full session notes. <!-- facts:teaching_coverage -->85 of 91 nodes are taught; the furthest sits 1 hops from a reading<!-- /facts -->,
  against a coverage checklist of <!-- facts:core_items -->69<!-- /facts --> items (`COVERAGE.md`).
- The explorer renders in headless Chrome at 1280x687 and 390x844 with zero page
  overflow, zero label overlaps over four consecutive loads, and a working
  inspector, search, year scrubber, type filters and prose-mention toggle. The
  live copy was verified the same way over HTTPS.

## Commands

```bash
# build
.venv/bin/python scripts/build_graph.py          # add --strict to fail on warnings

# build, bundle, serve on 127.0.0.1:8080
./scripts/preview.sh

# refresh the counts in README / course/README / HANDOFF / index.html meta
.venv/bin/python scripts/docs_facts.py --write    # --check is what CI runs

# inspect the compiled data
python3 -c "import json;d=json.load(open('dist/index.json'));print(d['meta'])"
```

The venv is already created. If it is missing:
`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

## Gotchas

- `dist/` is gitignored and is not committed. `scripts/preview.sh` recreates it.
  Opening `dist/index.html` from the filesystem fails because the page fetches
  `index.json` and `notes/`; serve it over HTTP.
- Node ids are filenames. Renaming a note breaks every edge and wikilink that
  points at it, and the build lists each one, so rename in one pass.
- `era` is a closed list of five values. A year range belongs in `year_start`
  and `year_end`, not in `era`.
- Scope rule from the 2026-11-27 decisions: producers, directors and performers
  get nodes. No editor or DP nodes, no episode type. Studios stay in
  `network_or_studio`. See `SCHEMA.md`.
- CI runs `--strict`, so a note with no `sources:` fails the build. That is
  deliberate: an unsourced claim gets cut rather than hedged. The
  five-factor script app node was removed for exactly that reason, because the
  detail traced back to the design conversation and nothing else.

## Next step

Phase 4: grow the graph. The course layer is finished, so the gaps are now entirely
on the checklist side: 17 items are missing and 25 are thin (`COVERAGE.md`). The
missing set is all lineage or comparison work, which is why it did not block the
teaching: `bad-blood`, `consent-form`, `patrick`, `primetime`, `spermworld`,
`the-inventor`, `wecrashed`, the two final Rehearsal episodes that were written last
on purpose (`rehearsal-s01e05-apocalypto`, `rehearsal-s01e06-pretend-daddy`), and
eight lineage works from `candid-camera` and `an-american-family` through
`the-act-of-killing` and `the-truman-show`.

Two things to know before claiming any of them. The two missing Rehearsal episodes
are the heaviest single notes in the vault (900 words, three sources) and the only
ones that cannot be sourced from recaps, so they need real viewing. And the ancestry
items will change the map's shape more than their numbers suggest, because they are
mostly 1968 to 2003 and the graph is currently dense in 2013 onwards.

The queue is seeded. `pipeline/backlog.yml` now carries 41 open targets: 25 `deepen`
entries ranked core-first by how far each note sits below its bar, then 16 node
targets for the missing checklist items. `primetime` is the one item left unqueued,
because it had no defensible year. That is what the two-hourly cron will work through,
one target at a time, so nothing needs to be claimed by hand unless a session wants
to move faster.

Shipping stays automated: push to `main` on https://github.com/vacuumboots/atlas and CI
runs the tests, compiles both artifacts, and deploys to `/srv/returnspace/atlas`.

## Course layer

`course/syllabus.yml` holds <!-- facts:module_count -->12<!-- /facts --> modules and <!-- facts:reading_count -->106<!-- /facts --> readings.
`scripts/build_course.py` resolves every reading against `index.json` and emits
`dist/course.json`. `course/README.md` documents the format. The UI's Course mode lives
in `web/course.js` + `web/course.css`, and talks to the map only through `window.atlas`
in `app.js`. Two tests guard the curriculum: every node must be a reading somewhere, and
each module's `types` must cover its own readings or the map silently hides them.

Depth layer: a module may also carry `objectives`, `terms`, `sessions` (400-word
minimum lecture plus discussion prompts) and `assignment` with criteria. Only modules
with `sessions` count as `authored` in `meta`, and the overview page prints that count.
All twelve modules are authored now: 29 sessions, 15,731 lecture words. Module IV
remains the exemplar for form, and its sessions are the shortest, so it is the right
place to start when writing a new one.

## Content pipeline

`pipeline/backlog.yml` is the queue of missing nodes; `pipeline/AGENT_BRIEF.md` is the
contract an agent follows; `pipeline/state.json` records claims and outcomes.
`scripts/pipeline.py` owns claim/release/validate and `scripts/check_sources.py` fetches
every citation in the vault, failing the gate on a dead URL. The gate is: graph strict,
course compile, source check, tests. An agent that skips it cannot ship.

To run a pass: `.venv/bin/python scripts/pipeline.py next`, hand the JSON target to a
Hermes subagent with the brief, then `validate` after it reports.

The loop is also scheduled: cron job `8e157c86aef9` (atlas-content-pipeline) runs
Mondays at 09:00, claims one target, and pushes only on a green gate. A run that cannot
source a node releases it as failed with a reason and touches nothing else.
