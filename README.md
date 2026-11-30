# Atlas

Live at **https://atlas.returnspace.net**

A relational map of one of the stranger loops in recent culture: a documentary
filmmaker who rehearses reality, a founder who says her public self was a
character, and the actor who has played that character twice, once in a drama and
once in the documentary that outlived its subject.

The app is called Atlas. The vault is plain Markdown with typed YAML edges,
authored in Obsidian. A Python script compiles it into an index plus one file per
note, and a static page renders it as an explorable map. No framework, no build
tooling beyond one script.

## What is in the graph

One note per entity, filed by type, 2003 to 2026:

- **people**: Fielder, Holmes, Seyfried, Stone, Oppenheim, Evans, Abbott, Wilson,
  Safdie
- **personas**: Nathan On Your Side, Character Nathan, Asher Siegel,
  Deep-Voice Elizabeth, Dropout Holmes
- **works**: 22 Minutes, Love and Cameras in America, Nathan for You, Finding
  Frances, How To, The Dropout, The Rehearsal, The Curse, You Can See Everything
- **mechanisms**: the Fielder Method, surrogate casting, premise derailment,
  ontological layer shift
- **artifacts**: the black turtleneck, the chest laptop harness, the five-factor
  script app

## Three levels

**The map** is for following a thread: click a node, read its note, jump along an
edge.

<!-- facts:scale -->80 notes, 80 nodes, 169 typed edges, 217 wikilink mentions, 6 node types, 12 predicates.<!-- /facts -->

**The course** (`#course`) is for being taught: <!-- facts:module_count -->12<!-- /facts --> modules and <!-- facts:reading_count -->101<!-- /facts -->
readings, arranged as an argument rather than a release calendar. Each module sets the
map's year window and type filter and lights only its own readings, so switching
between reading and looking is one click.

**A taught module** is the deepest level: objectives, two 90-minute sessions with
prose lectures, a seminar list, definitions, and a written assignment with criteria.
<!-- facts:authored_count -->12<!-- /facts --> of <!-- facts:module_count -->12<!-- /facts --> is written that way so far. The overview page states the count rather
than implying the rest are finished.

The course is not a separate write-up. It is YAML compiled against the graph: every
reading is a node id that must resolve, so a lesson cannot outlive its evidence. There
is no quiz. Reading a map is the exercise; adding an assessed one would have meant
inventing a second, weaker dataset to grade against.

## How content is added

The graph is grown by agents, not by hand, against a queue and a gate:

```
pipeline/backlog.yml   one target per missing node: type, era, strategy, why, leads
pipeline/AGENT_BRIEF.md  what an agent must do: research rules, schema, writing rules
pipeline/state.json    who claimed what, and how it ended
scripts/pipeline.py    status | next | claim | release | validate
scripts/check_sources.py  fetches every cited URL; dead citation fails the gate
```

A run is: claim a target, open every page you intend to cite, write the note, wire the
reciprocal edges, then `pipeline.py validate`. The gate is the compiler under
`--strict` (schema, folder/type, edges, two-way provenance), the course compiler, the
source fetcher, the coverage report, and the artifact tests. Nothing merges on a red
gate.

`pipeline/core.yml` is the checklist: every item the course must cover, with the depth
it needs (sources, note length, taught, taught in a session). `scripts/coverage.py`
measures the vault and the course against it and writes `COVERAGE.md`. It is advisory
by default because it started at zero covered, and a gate that is red from day one gets
ignored. Today it says <!-- facts:coverage -->37 covered, 15 thin, 17 missing of 69 core-checklist items<!-- /facts -->, which is the honest state of a
graph built as seeds rather than essays.

`leads` in the backlog are where to start looking, never citations. The fetcher exists
because the characteristic failure of an agent writing a bibliography is a confident,
well-formed, entirely fictional URL, and no amount of prose quality catches it.

## How it is built

```
vault/          31 Obsidian notes, YAML frontmatter, sources per note
course/         syllabus.yml: modules, readings; compiled, never hand-rendered
pipeline/       backlog.yml, core.yml, AGENT_BRIEF.md, PARALLEL.md, state.json
scripts/
  build_graph.py   parse → validate → resolve edges → render markdown → index.json + notes/
  build_course.py  resolve readings → course.json
  bundle.py        content-hash asset URLs into dist/
  pipeline.py      claim / release / validate
  check_sources.py fetch every citation, fail on dead URLs
  docs_facts.py    fill the fact slots in README, course/README, web/index.html
web/            index.html, app.js (map), course.js (lessons), CSS, vendored d3
tests/          invariants asserted against the emitted artifacts
dist/           index.json + notes/ + course.json + the static bundle; never committed
```

Both compilers are deterministic: no timestamps, a content hash over the payload, and
CI rebuilds each artifact and `cmp`s it to prove the bytes are identical. `--strict`
turns every provenance warning into a failure. `python -m unittest discover -s tests`
checks the invariants the artifacts promise: edge endpoints, unique ids, two sources
per note, sources actually cited in the rendered HTML, every reading resolving to a
node, every core checklist item taught and every other node reachable from a reading,
every module's type filter covering its own readings, the teaching bar for any module
that claims sessions, and stable hashes across rebuilds. The authoritative list
is `tests/test_artifacts.py`; this paragraph is a summary of it, not a substitute.

Numbers in these documents are not hand-maintained either. Every count above lives in
a slot filled by `scripts/docs_facts.py` from `dist/`, and CI fails when a slot no
longer matches the build, so a stale figure is a red gate rather than a wrong sentence.

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/build_graph.py
cp web/index.html web/style.css web/app.js dist/
python3 -m http.server 8080 --directory dist
```

Open http://localhost:8080. Serve it over `127.0.0.1` or `localhost` rather than
opening the file directly, because the page fetches `index.json` and then one note
body per click.

## Layout

```text
fielder/
  vault/                 published notes, one entity per file
    01-people/           person
    02-personas/         persona
    03-works/            work, broadcast-segment
    04-mechanisms/       mechanism
    05-artifacts/        artifact
  _templates/            Obsidian templates, one per node type
  _drafts/               not compiled; scratch notes live here
  scripts/build_graph.py compiler and validator
  web/                   index.html, style.css, app.js
  dist/                  build output, gitignored
  deploy/Caddyfile.atlas intended Caddy block, not deployed
  SCHEMA.md              node types, predicates, eras, rules
  ROADMAP.md             what is done and what is next
```

## Adding an entity

1. Copy the matching template from `_templates/` into the right vault folder.
2. Name the file with the kebab-case id you want in the URL, e.g.
   `spermworld.md` becomes `#node=spermworld`.
3. Fill the frontmatter. Every id you reference in `edges:` must already exist.
4. Link in prose with `[[wikilink]]` for relationships you do not need to filter.
5. Run `.venv/bin/python scripts/build_graph.py`. It fails on unknown predicates,
   missing fields, a type in the wrong folder, or any broken link, and names the
   file and the line's owner.

## Design decisions

**Typed edges, not a hairball.** A plain `[[link]]` graph becomes a cloud of dots
past a few hundred notes. Every relationship here carries a predicate from a
fixed list, so the map can be filtered and coloured by *why* two things connect.
Prose links still register, but as a secondary dashed layer you can switch off.

**One entity per note, split on layer shifts.** Fielder the director, Character
Nathan the on-screen foil, and Asher Siegel the fictional mirror are three nodes,
not one. The same for Holmes, Deep-Voice Elizabeth, and Dropout Holmes. The
ontology is the argument.

**The layout is data, not an animation.** The browser used to solve the graph on
every load: a force simulation that settled differently for each visitor, moved for a
second before it was readable, and cost more CPU the bigger the vault got. Positions
are computed at build time (`scripts/layout.py`, eras as territory, deterministic),
shipped in the index, and drawn straight to the screen. Same build, same picture, at
zero runtime cost. Seeded-by-era is a design decision, not a physics accident: it means
the map has regions you can learn.

**An index and a body per note, not one bundle.** Every rendered note in one file
is fine at thirty nodes and is the first thing that breaks at a few thousand. On a
generated 2,000-node vault the bundle would have been 10.4 MB; the index is 2.2 MB,
or 80 KB gzipped, and each note body costs under a kilobyte when someone opens it.
The map loads `index.json` with what the canvas, the search and the lesson layer
need, then fetches `notes/<id>.json` on selection and caches it for the session. The
split is asserted rather than trusted: a test fails if a body or a source list creeps
back into the index, and the content hash covers both sides, so a prose edit still
changes the build's identity.

**Sources are data, and the build polices them.** Each note carries at least two
`sources:` entries, and every factual claim in the body carries an inline citation
link. The compiler enforces this in both directions: a body link that is not in the
frontmatter is an error, and a listed source that is never cited is a warning. Under
`--strict` both fail the build, so a claim cannot outlive its evidence.

The one artifact that started this rule was cut and later reinstated: a
script-delivery app that had no source until a Guardian interview supplied one. The
note records that history rather than hiding it.

**Subdomain, not subpath.** A root-relative `./index.json` fetch and clean hash
routing are worth more than shared domain authority. `atlas.returnspace.net` is
the intended home.

## Status

Schema, vault, compiler, CI gate and the explorer are built and verified, and the
site is live at `https://atlas.returnspace.net` with the map and the compiled course
served from the same build. What remains is depth rather than plumbing: `COVERAGE.md`
measures how much of the core checklist is actually written, and `ROADMAP.md` says
what comes next.

## The source conversation

This repository began as a Gemini conversation, kept verbatim at
`docs/source-conversation/gemini-session-2026-11-27.md`. It is the design record.
Where this implementation differs from it, the differences are deliberate and
listed in `ROADMAP.md`.
