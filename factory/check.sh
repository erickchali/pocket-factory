#!/usr/bin/env bash
# Station 4 · Check. Every deterministic gate. Exit 0 only if all pass.
# The Stop hook, run.sh, the worker and CI all call this same script.
set -uo pipefail
cd "$(dirname "$0")/.."
unset VIRTUAL_ENV  # so uv always uses backend/.venv, whatever shell this runs from
failed=()

gate() {  # gate <name> "<command>"
  if out=$(bash -c "$2" 2>&1); then echo "✓ $1"
  else echo "✗ $1"; tail -n 15 <<<"$out"; failed+=("$1"); fi
}

# Python API (ruff, mypy, pytest and pip-audit are dev dependencies)
gate ruff         "cd backend && uv run ruff check . && uv run ruff format --check ."
gate mypy         "cd backend && uv run mypy ."
gate pytest       "cd backend && uv run pytest -q"
gate pip-audit    "cd backend && uv run pip-audit"

# TypeScript web
gate eslint       "cd frontend && npm run -s lint"
# Regenerate TS types from the API first, so tsc fails if a
# backend change broke the frontend.
gate api-contract "cd frontend && npm run -s gen:api"
gate tsc          "cd frontend && npx tsc --noEmit"
gate vitest       "cd frontend && npx vitest run"
gate npm-audit    "cd frontend && npm audit --audit-level=high"

# Whole repo
gate secrets      "gitleaks detect --no-banner"
gate openspec     "openspec validate --all --no-interactive"

if ((${#failed[@]})); then echo "FAIL: ${failed[*]}"; exit 1; fi
echo "PASS"
