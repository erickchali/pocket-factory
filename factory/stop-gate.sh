#!/usr/bin/env bash
# Station 4 · Runs every time Claude tries to end its turn.
# Exit 2 means "not done": stderr goes back to Claude as feedback.
input=$(cat)
cd "$CLAUDE_PROJECT_DIR"

# Nothing changed (Claude only answered a question): let it stop.
[ -z "$(git status --porcelain)" ] && exit 0

# All gates green: let it stop.
out=$(factory/check.sh 2>&1) && exit 0

# Already sent back once and still red: stop, so you can look.
if jq -e '.stop_hook_active' <<<"$input" >/dev/null; then
  echo "$out"; exit 0
fi

echo "factory/check.sh failed. Fix these before you finish:" >&2
echo "$out" >&2
exit 2
