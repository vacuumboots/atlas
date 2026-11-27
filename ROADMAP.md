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

Prepared on 2026-11-27. `docs/DEPLOY.md` holds the exact commands, and
`deploy/Caddyfile.atlas` validates against the droplet's own `caddy:2` image
(`caddy validate` returns "Valid configuration"). What is left is DNS, one root
command, and the repo.

Order is fixed, because Caddy starts certificate issuance the moment a hostname
appears in its config:

1. **DNS, in the Cloudflare dashboard.** Add `A atlas` to `143.110.130.232` with
   the proxy off. The zone is on Cloudflare and there is no API token on this
   machine, so this is the one step that needs somebody to log in. No wildcard
   record exists, so `atlas` does not resolve today.
2. **Document root, in the DigitalOcean console, once.**
   `mkdir -p /srv/atlas && chown deploy:deploy /srv/atlas`. `deploy` is in the
   sudo group but sudo is password-protected, so this is the only root step.
3. **Serve it.** Add `- /srv/atlas:/srv/atlas:ro` to the caddy service, append
   `import Caddyfile.atlas` to `/srv/returnspace/Caddyfile`, then
   `docker compose up -d caddy`. A restart is not enough; a new bind mount needs
   `up -d`.
4. **Repo and deploy.** Create `vacuumboots/atlas`, add a project-specific
   ed25519 key to the deploy account, set `ATLAS_SSH_KEY`, `ATLAS_SSH_HOST` and
   `ATLAS_SSH_USER`. The workflow prints a skip message while those are absent,
   so the repo stays green before it is wired.
5. **Pin D3** to an exact version with an integrity hash. It currently loads
   major version 7 from a CDN, which is a floating dependency on a public site.

**Acceptance**

- `dig +short A atlas.returnspace.net` returns `143.110.130.232`.
- `curl -sI https://atlas.returnspace.net/` returns 200 over TLS.
- `sha256sum` of `index.html`, `app.js`, `style.css` and `graph.json` matches
  between the local `dist/` and the live host after a deploy.
- `graph.json` comes back with `max-age=60, must-revalidate`; the JS and CSS come
  back with `max-age=86400`.
- A node click on the live URL opens the inspector and the URL hash changes.

**Risk:** the droplet has 458 MB of RAM and no swap. Do not put a build step on
it. Build on the runner, ship four files.

## Phase 2: Provenance depth

The graph currently leans on two sources: the A24 film page and one Guardian
piece. That is enough to defend a node's existence and not enough to defend its
claims.

1. Add per-work sources: the Rolling Stone interview, the NYFF Q&A coverage, the
   Telluride coverage, and the Theranos trial record for the Holmes note.
2. Go note by note and ask whether the cited page actually supports the
   sentences above it. A film's own marketing page cannot support a claim about
   its reception or its editing.
3. Where a claim has no source after that pass, rewrite it as observation about
   the work rather than assertion about the world, or cut it.

**Acceptance:** every bullet under "Key moments" on a `person` note traces to a
cited page, and no note cites the same single page more than twice.

## Phase 3: Guided paths

The graph answers "what is connected to this". It does not yet answer "where do I
start". Curated sequences fix that without adding nodes.

1. Put paths outside `vault/` in `paths/*.yml`, so the compiler can validate node
   ids without treating a path as an entity.
2. Shape: `id`, `title`, `blurb`, `steps` (ordered node ids with a one-line
   caption each).
3. Compiler validates every id in every step and emits paths alongside nodes.
4. UI: a path mode reached by `#path=<id>`, next and previous controls at 44px or
   larger, keyboard arrows, and the current step highlighted in the graph.
5. Ship three: the surrogate casting arc, the Emma Stone bridge, and the
   Canadian prequel to A24.

**Acceptance:** three paths, six to ten steps each, zero validation errors, and
the back and forward controls work at 390px wide without horizontal overflow.

## Phase 4: Grow the graph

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
7. **One artifact was invented.** The export listed a `five-factor-script-app`
   artifact and asked an exam question that presupposed it. Nothing supports the
   claim: the detail exists only in that conversation, and the project owner does
   not recognise it. The node is deleted, the two edges and one wikilink that
   referenced it are gone, and CI runs `--strict` so an uncited note fails the
   build.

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
