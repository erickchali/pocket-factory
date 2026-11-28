#!/usr/bin/env bash
# The builder may never change the factory itself. This fails if the working
# tree differs from main in any of these paths. run.sh and the Level 5 worker
# run main's copy of this script, so a change branch can't weaken it.
# Usage: factory/guard.sh [repo-dir]
set -uo pipefail
cd "${1:-$(dirname "$0")/..}"
protected=(factory dashboard .claude .agents .codex .github AGENTS.md CLAUDE.md openspec/config.yaml)

changed=$( { git diff --name-only main -- "${protected[@]}"
             git ls-files --others --exclude-standard -- "${protected[@]}"; } | sort -u )
if [ -n "$changed" ]; then
  echo "The builder changed the factory itself:"
  echo "$changed"
  exit 1
fi
echo "✓ factory untouched"
