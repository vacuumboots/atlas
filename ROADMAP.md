# Roadmap

Snapshot on 2026-11-27: 29 nodes, 207 edges (84 typed, 123 mentioned), strict
build exits 0, explorer verified in headless Chrome at 1280x687 and 390x844.
These numbers are a snapshot, not a specification. `scripts/build_graph.py` is
the source of truth and prints the current totals on every run.

## Where the project is

| Piece | State |
| :--- | :--- |
| Schema | 6 node types, 9 predicates, 5 eras, folder-to-type rule, node-scope rule |
| Vault | 29 notes, every edge resolving, every note sourced |
| Compiler | 4 passes, deterministic output, orphan and uncited warnings, `--strict` |
| Explorer | D3 force graph, typed edges, filters, year scrubber, search, inspector |
| CI | `.github/workflows/build-and-validate.yml`, running `--strict` |
| Deployment | Not started. `deploy/Caddyfile.atlas` is written and untested |

## Locked decisions

Recorded so they are not relitigated in three weeks.

- The app is called **Atlas**, at `atlas.returnspace.net`. Subdomain, not subpath.
- **Producers, directors and performers get nodes.** Editors, DPs and studios do
  not. Studios stay in the `network_or_studio` field.
- **Episodes do not get a type.** A structurally important one is a `work`.
- **Uncited claims get cut, not hedged.** CI enforces it.
- The vault is authored in Obsidian, and the shipped artifact is static files.

## Phase 1: Ship it

**Live at https://atlas.returnspace.net since 2026-11-27.** Deployed without
root: the build lives at `/srv/returnspace/atlas`, which `deploy` already owns,
and is mounted into the existing caddy container at `/srv/atlas`. That turned out
to matter, because the droplet console has no usable login: `PermitRootLogin no`,
`PasswordAuthentication no`, and neither root nor `deploy` has a password.

Done: the DNS record, two compose mounts, `import Caddyfile.atlas`, a certificate
issued by TLS-ALPN-01, and the bundle rsynced. `docs/DEPLOY.md` is the record.

Verified: 200 over TLS, sha256 identical per file between local `dist/` and the
live host, `graph.json` at `max-age=60, must-revalidate`, JS and CSS at
`max-age=86400`, `/.env` answering 404, and 29 nodes with 84 edges rendering in
Chrome over HTTPS with a working inspector and hash deep link.

Phase 1 is closed. Everything the phase set out to do is done:

1. **Repo and CI deploy.** `vacuumboots/atlas` is public, a project-specific
   ed25519 key is authorised on the deploy account, the three secrets exist, and a
   push to `main` builds and rsyncs to `/srv/returnspace/atlas/`. Verified by
   matching live and local sha256 for all five files.
2. **Vendored D3.** `web/vendor/d3.v7.min.js` (7.9.0, 280 KB) is committed, so the
   build has no floating dependency and the site has no third-party runtime.

**Risk:** the droplet has 458 MB of RAM and no swap. Do not put a build step on
it. Build on the runner, ship five files.

## Phase 2: Provenance depth

**Closed 2026-11-27.** Every note now carries at least two sources and every factual
claim carries an inline citation: 83 citations over 24 distinct URLs, all fetched and
checked during the pass.

What changed:

- Added per-work and per-person sources: the Telluride review, the Q&A coverage, two
  Guardian pieces, and Wikipedia entries for the works and people.
- Read each cited page against the sentences above it, and rewrote the claims that the
  page did not support. Several did not survive: the "character I created" line is a
  disputed New York Times attribution rather than a Holmes quote, and it is now
  recorded that way. The 45-minute broadcast cut and the award claimed for
  *Love and Cameras in America* had no source at all and were removed.
- Made provenance enforceable in the compiler, not just documented: a body link that is
  not in the frontmatter fails the build, and a listed source that is never cited warns.
  Strict mode is on, so the gate is real.

**Acceptance met:** every Key moments bullet on a person note carries a citation, every
note has two or more distinct sources, and the build is clean under `--strict`.

**Watch item:** two Guardian URLs return 403 to `curl` because of bot management. They
are real (both were read in full), so verify them with a browser or an extracting tool
rather than treating a 403 as a dead link.

## Phase 3: The course layer

**Closed 2026-11-27.** The graph answered "what is connected to this" and nothing
answered "where do I start". It shipped at that point as a seven-module course.

1. `course/syllabus.yml` holds the lessons: code, title, abstract, modules (id,
   title, year window, node types, readings, optional comparison set, essay) and a
   seven-question final assessment.
2. `scripts/build_course.py` resolves every node id against `dist/graph.json` and
   emits `dist/course.json`. It fails on an unknown id, an answer that is not one of
   its own options, an answer whose claimed edge does not exist, or a node whose type
   does not match the claim.
3. The UI gained a real second mode: a reading rail, module essays, reading chips that
   open the map, a comparison table generated from graph fields, and a quiz that
   grades against the compiled answer key and stores progress locally.
4. `tests/test_artifacts.py` asserts the invariants on the emitted artifacts: edge
   endpoints, unique ids, two sources per note, sources cited in the HTML, one correct
   option per question, stable content hashes across rebuilds, no wall-clock fields.
5. CI runs the suite before the build and `cmp`s both manifests to prove the rebuild
   is byte-identical.

**Acceptance met:** 12 modules, 52 readings (31 distinct, so every node in the graph is
taught), every module opens on the map with the right year window and exactly its
readings lit; no text leaks (`null`, `undefined`) in any module; 390px layout has zero
horizontal overflow and 72px tap targets.

**Cut after review:** the seven-question final assessment. A quiz on top of a map
invents a second dataset (options, correct answers, rationales) and grades the reader
against the graph rather than letting the graph be the argument. The compiled answer
key was the best-engineered part of the layer and the least necessary, so the whole
assessment came out and the space went to content instead.

## Phase 3b: The agentic content pipeline

**Closed 2026-11-27.** The scaling advice in the source spec is not a feature list, it
is an ops model: decompose atomically, ingest mechanically, expand along bridges. That
is agent work, so the repo now carries the rails an agent runs against.

1. `pipeline/backlog.yml` is the queue: ten targets, each with a type, era, strategy
   (gap, decomposition, crew-bridge, lineage), a reason, and leads. Leads are places to
   start looking, never citations.
2. `pipeline/AGENT_BRIEF.md` is the contract: open every page you cite, two independent
   sources, inline citation per factual sentence, cut rather than hedge, no invented
   leads.
3. `scripts/pipeline.py` owns the bookkeeping (`status`, `next`, `claim`, `release`) and
   the gate (`validate`), so an agent cannot grade its own work.
4. `scripts/check_sources.py` fetches every citation in the vault, caches results for a
   week, retries 429s, and fails the gate on a dead URL. It exists because the
   characteristic agent failure here is a well-formed, confident, fictional source.
5. The first target was run end to end by a Hermes subagent against this brief.

**Acceptance:** a target can be claimed, written, validated and released by an agent
with no human editing, and the gate is the only thing that decides whether it ships.

## Phase 3c: Depth, not just breadth

**In progress.** Twelve modules with readings is a syllabus outline. A college course
has units, and a unit has objectives, lectures, seminars, definitions and written work.

1. The schema gained `objectives`, `terms`, `sessions` (each with a 400-word minimum
   lecture and discussion prompts) and `assignment` (prompt plus checkable criteria).
2. The compiler emits `meta.authored_count`, `session_count` and `lecture_words`, and
   warns when a session is thin, an objective is missing, or criteria are fewer than
   three.
3. `meta.authored_count` is printed on the overview page, so the site states how much
   of the course is actually written rather than implying all of it is.
4. Module IV is written to the bar as the exemplar: 4 objectives, 5 terms, 2 sessions,
   855 words of lecture, 6 seminar prompts, a 1000-word assignment with 5 criteria.
5. The test suite refuses to let a module claim to be taught unless it meets the bar,
   so "authored" cannot drift into meaning "has a paragraph".

**Remaining work:** eleven modules, queued as `kind: lesson` targets in
`pipeline/backlog.yml` so the weekly agent writes them against the same gate. Then the
graph, because a course built on 31 nodes runs out of evidence around module five.

## Phase 4: Grow the graph

**Next.** A course built on 31 nodes runs out of evidence around module five. Breadth
is the constraint now, and the backlog already holds the targets.

1. TMDB ingestion for cast, directors and producers of the existing works,
   filtered by the scope rule rather than dumped wholesale.
2. Ancestors and siblings: F for Fake, The Act of Killing, Close-Up,
   Symbiopsychotaxiplasm, Inventing Anna, WeCrashed, Bad Blood.
3. More works per era, so the timeline slider has something to do between 2010
   and 2022.

**Acceptance:** no orphan or uncited warnings at strict; every node type and
every predicate still has at least one example; label overlaps remain zero at
1280 wide after the count doubles; build stays under one second.

## Phase 5: Public polish

1. An about overlay that explains the ontology, because typed edges are the whole
   idea and nobody discovers that by clicking.
2. Open Graph and Twitter card metadata, a favicon, and a hero screenshot
   produced by the probe rather than by hand.
3. Accessibility pass: `prefers-reduced-motion`, focus states on every control,
   `aria-live` on the inspector, a skip link, and a measured contrast check on
   every text and background pair.
4. A line on returnspace.net linking here, and a short write-up of the schema.

**Acceptance:** keyboard-only navigation reaches every control, contrast measures
at least 4.5:1 for body text, and the page works with JavaScript disabled well
enough to say what it is.

## Watch items

- **Counts in prose go stale fast.** Every vault edit moves them. Quote the
  build, and update every doc that repeats a number in the same commit.
- **Force layout is random.** "It looks fine on my machine" is not verification.
  Assert label overlaps, edge endpoints and viewport fit with a probe.
- **One source per fact is fragile.** A single dead URL should never take a node
  out of the map.
- **The filename is the URL.** Renaming a note breaks every inbound link; do it
  in one pass and read the build's casualty list.

## Out of scope

User accounts, a CMS, a search backend, a graph database, and Kubernetes-style
deployment. Also out: episode nodes, crew credits, and company nodes. If the
vault passes roughly a thousand nodes, revisit the renderer (Sigma or WebGL)
rather than the schema.

## Deliberate departures from the source conversation

The Gemini export proposed the architecture. Implementing it exposed seven things
worth recording, because each one would have shipped a bug or a false claim.

1. **Predicate vocabulary.** `bridged_by` was used in both directions on different
   notes, which makes it unauthorable. Replaced with `bridges` (person to person,
   "this person brokered the introduction") and `produced` for producer credits.
   A generic `worked_on` crew predicate was tried and removed: editors and
   cinematographers are out of scope, so the predicate had no honest users.
2. **Era was doing two jobs.** Some notes carried `era: "2007-2026"`, mixing a
   controlled tag with a year range. Era is now a closed list of five periods and
   the range lives in `year_start` and `year_end`.
3. **The front end lost its edges on re-render.** Cloning an edge with spread
   syntax copies the endpoints D3 mutated into node objects on the previous
   render, so a filter change drew links to last frame's coordinates. Edges are
   now re-normalised to string ids on every render, and layout is cached per node
   id so filtering does not reshuffle the map.
4. **Zoom reset on every render.** The export rebuilt the whole SVG on each
   filter change, which discards the transform. The SVG structure is now built
   once and only data is joined.
5. **The build had no provenance and no folder check.** Added `sources:` and a
   warning for uncited notes, plus a folder-to-type rule so a persona cannot
   quietly live in `01-people/`.
6. **`cp -r web/* dist/` before `dist/` exists.** The local preview command in the
   export fails on a clean checkout because the compiler creates `dist/` but the
   workflow copied into it unconditionally. Fixed in the workflow and documented
   in the README.
7. **One artifact was invented, cut, then reinstated.** The export listed a
   `five-factor-script-app` artifact and asked an exam question that presupposed it.
   Nothing in the graph supported it and the project owner did not recognise it, so the
   node was deleted and CI tightened. A later search found Seyfried describing exactly
   that arrangement in a Guardian interview, so the node is back and cited, with the
   history recorded in the note itself. Both halves matter: unverifiable detail gets
   cut, and cutting is not permanent.

## Questions

Closed:

- Episodes: no separate type. Decided 2026-11-27.
- Crew: producers, directors and performers only. Decided 2026-11-27.
- Name and host: Atlas, on its own subdomain. Decided 2026-11-27.

Open:

- How much of the wider meta-documentary lineage belongs before the map stops
  being about this universe?
- Does the atlas share visual chrome with returnspace.net, or stand alone?
- Do guided paths belong in the same repo, or become a second dataset the same
  compiler reads?
