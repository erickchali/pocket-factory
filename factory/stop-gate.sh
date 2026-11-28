#!/usr/bin/env bash
# Station 4 · Runs every time the agent tries to end its turn.
# Claude Code calls it from .claude/settings.json, Codex from .codex/hooks.json.
# Printing {"decision": "block", "reason": ...} means "not done yet": both tools
# send the reason back to the agent and let it keep working.
input=$(cat)
cd "${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel)}"

# Nothing changed (the agent only answered a question): let it stop.
[ -z "$(git status --porcelain)" ] && exit 0

# All gates green: let it stop.
out=$(factory/check.sh 2>&1) && exit 0

# Already sent back once and still red: stop, so you can look.
if jq -e '.stop_hook_active' <<<"$input" >/dev/null; then
  echo "$out" >&2
  exit 0
fi

jq -n --arg out "$out" \
  '{decision: "block", reason: ("factory/check.sh failed. Fix these before you finish:\n" + $out)}'
exit 0
