#!/usr/bin/env bash
# One command for "is this change acceptable": lint, tests with coverage, frontend types.
# Stops at the first failure. CI (.github/workflows/api-ci.yml) runs the same Python steps.
# Makes no model call and runs no paper.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [ -x "$ROOT/.venv/bin/python" ]; then PY="$ROOT/.venv/bin/python"; else PY="python"; fi

echo "== ruff check =="
"$PY" -m ruff check apps/api scripts

echo "== pytest (coverage is a report, not a threshold) =="
(cd apps/api && "$PY" -m pytest -q tests --cov=app --cov="$ROOT/scripts" --cov-report=term:skip-covered)

echo "== tsc (frontend types, no build) =="
if [ -d apps/web/node_modules ]; then
  (cd apps/web && npx --no-install tsc --noEmit --incremental false)
else
  echo "skipped: apps/web/node_modules is absent (run 'npm install' in apps/web)"
fi

echo "== all checks passed =="
