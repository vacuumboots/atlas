# Roadmap

## Done

- Schema: six node types, nine predicates, five eras, folder-to-type enforcement,
  and a written rule for who earns a node.
- Vault: 29 seed notes spanning 2003 to 2026, every edge resolving, every note
  carrying at least one source.
- Compiler: `scripts/build_graph.py`, four passes, deterministic output,
  `--strict` mode, orphan and uncited-note warnings.
- Front end: `web/`, D3 force graph, typed edge colours, parallel-edge arcs,
  type chips, year scrubber, search, prose-mention toggle, hash deep links,
  inspector with rendered note, relation pills, source list.
- CI: `.github/workflows/build-and-validate.yml`, running strict.

## Next, in order

1. **Deploy.** Pick the hostname (`atlas.returnspace.net` is the default), create
   the DNS record, decide the document root given the droplet's no-sudo deploy
   user, then add a deploy job. The Caddy block is written but untested.
2. **Second source per core claim.** The A24 film page and one Guardian piece
   currently carry most of the graph. Add the Rolling Stone interview, the NYFF
   Q&A, and the Telluride coverage, and cite per note rather than globally.
3. **Guided paths.** Curated sequences ("the surrogate casting arc", "the Emma
   Stone bridge") so a first-time visitor is walked through the argument instead
   of dropped into a hairball.
4. **Scale-out ingestion.** TMDB for cast, directors and producers, more works
   per era, and a second pass over the True Crime and meta-documentary ancestors
   (F for Fake, The Act of Killing, Close-Up, Inventing Anna). People who set the
   creative terms or appear on camera only, per the scope rule in `SCHEMA.md`.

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
   once and only data is joined; the zoom transform survives.
5. **The build had no provenance and no folder check.** Added `sources:` and a
   warning for uncited notes, plus a folder-to-type rule so a persona cannot
   quietly live in `01-people/`.
6. **`cp -r web/* dist/` before `dist/` exists.** The local preview command in the
   export fails on a clean checkout because the compiler creates `dist/` but the
   workflow copied into it unconditionally. Fixed in the workflow and documented
   in the README.
7. **One artifact was invented.** The export listed a `five-factor-script-app`
   artifact and asked an exam question that presupposed it. Nothing supports the
   claim: the detail exists only in that conversation, and the project owner does
   not recognise it. The node is deleted, the two edges and one wikilink that
   referenced it are gone, and CI now runs `--strict` so an uncited note fails the
   build. Unverifiable detail gets cut, not hedged.

## Closed questions

- **Episodes.** No separate node type. A structurally important segment like
  Finding Frances is a `work`. Decided 2026-11-27.
- **Crew.** Producers, directors and performers get nodes. Editors, DPs and
  studios do not; studios stay in `network_or_studio`. Decided 2026-11-27.

## Open questions

- How much of the wider meta-documentary lineage belongs before the map stops
  being about this universe?
- Does the atlas share visual chrome with returnspace.net, or stand alone?
