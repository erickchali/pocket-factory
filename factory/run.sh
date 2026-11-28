#!/usr/bin/env bash
# Level 4 · The conveyor. Drives one change from plan to pull request.
# Usage: factory/run.sh add-due-dates   (after factory/new.sh)
#
# Runs on your own login, through factory/agent.sh: Claude Code by default,
# Codex with FACTORY_AGENT=codex.
# FACTORY_APPROVE=auto skips the plan approval. Only for CI, where the
# pull request review is the human gate instead.
set -euo pipefail
cd "$(dirname "$0")/.."
change=$1
intent=$(jq -r --arg c "$change" \
  'select(.change == $c and .stage == "intake") | .intent' factory/ledger.jsonl)

ask() {  # ask <stage> <prompt>: one headless agent run that may edit files
  printf '%s' "$2" | factory/agent.sh "$change" "$1" edit
}

skill() {  # how to name a skill in a prompt, for the agent in use
  if [ "${FACTORY_AGENT:-claude}" = codex ]; then printf '$%s' "$1"; else printf 'the %s skill' "$1"; fi
}

guard() {  # main's copy of factory/guard.sh, so this branch can't have weakened it
  if ! git cat-file -e main:factory/guard.sh 2>/dev/null; then
    echo "factory/guard.sh isn't on main yet. Commit the factory to main first." >&2
    return 1
  fi
  git show main:factory/guard.sh | bash -s -- "$PWD"
}

# Station 2 · Plan, then you approve
ask plan "Use $(skill openspec-propose) to plan the change '$change'. Intent: $intent. Write no code."
openspec validate "$change"
if [ "${FACTORY_APPROVE:-}" != auto ]; then
  read -rp "Plan is in openspec/changes/$change. Approve it? [y/N] " ok
  [ "$ok" = y ] || exit 1
fi

# Stations 3 to 5 · Build, Check, Review, up to 3 tries
feedback=""
for attempt in 1 2 3; do
  ask "build#$attempt" "Use $(skill openspec-apply-change) to implement every task in '$change'. $feedback"
  guard || { echo "Stopping: the factory itself was changed. Your turn."; exit 1; }
  if report=$( { factory/check.sh && factory/review.sh "$change"; } 2>&1 ); then
    echo "Gates passed on attempt $attempt"; break
  fi
  if [ "$attempt" = 3 ]; then echo "$report"; echo "Three tries failed. Your turn."; exit 1; fi
  feedback="The last attempt failed these gates. Fix every item: $report"
done

# Station 6 · Ship. You read the pull request and merge it.
git add -A
git commit -m "feat: $change"
if ! git remote get-url origin >/dev/null 2>&1 || ! command -v gh >/dev/null; then
  echo "Committed on $(git branch --show-current). No remote or no gh here, so no pull request:"
  echo "read the diff (git diff main) and merge it yourself."
  exit 0
fi
git push -u origin HEAD
gh pr create --fill
