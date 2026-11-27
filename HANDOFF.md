# Handoff

State of the project at the end of the first build session, 2026-11-27.

## What works

- **Live at https://atlas.returnspace.net**, deployed 2026-11-27 without root. The
  build is at `/srv/returnspace/atlas` on the droplet, mounted into the caddy
  container at `/srv/atlas`; the cache headers and TLS are in place.
- **Provenance is enforced.** Every note carries two or more sources and every factual
  claim carries an inline citation, 85 citations over 24 distinct URLs, checked during
  the pass. The compiler fails a body link that is missing from the frontmatter and
  warns on a listed source that is never cited.
- `vault/` holds 30 notes, all edges resolving, compiled without errors or warnings.
- `dist/graph.json` builds in about 0.2 seconds: 30 nodes, 85 typed edges,
  119 prose-mention edges.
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

# inspect the compiled data
python3 -c "import json;d=json.load(open('dist/graph.json'));print(d['meta'])"
```

The venv is already created. If it is missing:
`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

## Gotchas

- `dist/` is gitignored and is not committed. `scripts/preview.sh` recreates it.
  Opening `dist/index.html` from the filesystem fails because the page fetches
  `graph.json`; serve it over HTTP.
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

Phase 3: guided paths. The graph answers "what is connected to this" but not "where do
I start", and the fix is three curated sequences stored outside `vault/` so the compiler
can validate their node ids without treating a path as an entity.

Before that, one small piece of Phase 2 cleanup is worth knowing: two Guardian URLs
return 403 to `curl` because of bot management. Both were read in full during the
provenance pass, so treat a 403 as a tooling artefact, not a dead link.

Shipping stays automated: push to `main` on https://github.com/vacuumboots/atlas and CI
builds, validates and deploys to `/srv/returnspace/atlas`.
