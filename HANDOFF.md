# Handoff

State of the project at the end of the first build session, 2026-11-27.

## What works

- `vault/` holds 31 notes, all edges resolving, compiled without errors.
- `dist/graph.json` builds in about 0.2 seconds: 31 nodes, 88 typed edges,
  131 prose-mention edges.
- The explorer renders in headless Chrome at 1280x687 and 390x844 with zero page
  overflow, zero label overlaps over four consecutive loads, and a working
  inspector, search, year scrubber, type filters and prose-mention toggle.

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
- Two notes currently emit "no sources listed" warnings: the chest laptop harness
  and the five-factor script app. Both describe details that came out of the
  design conversation without a citation. Do not flip CI to `--strict` until they
  are cited or the specific claim is cut.

## Next step

Deployment. The Caddy block in `deploy/Caddyfile.atlas` is written but untested,
and the returnspace droplet runs a no-sudo `deploy` user, so the document root
needs deciding before the first push. Everything before that point is done.
