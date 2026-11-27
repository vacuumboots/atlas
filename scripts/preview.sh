#!/usr/bin/env bash
# Build the graph, assemble the static bundle, serve it on 127.0.0.1:8080.
set -euo pipefail

cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-.venv/bin/python}"
PORT="${PORT:-8080}"

if [[ ! -x "$PYTHON" ]]; then
  echo "No venv found. Run:" >&2
  echo "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 1
fi

"$PYTHON" scripts/build_graph.py
"$PYTHON" scripts/build_course.py
"$PYTHON" scripts/bundle.py
echo "Serving dist/ at http://127.0.0.1:${PORT}/  (Ctrl-C to stop)"
python3 -m http.server "$PORT" --bind 127.0.0.1 --directory dist
