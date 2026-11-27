#!/usr/bin/env bash
# Level 4 · The conveyor. Drives one change from plan to pull request.
# Usage: factory/run.sh add-due-dates   (after factory/new.sh)
# FACTORY_APPROVE=auto skips the plan approval. Only for CI, where the
# pull request review is the human gate instead.
set -euo pipefail
cd "$(dirname "$0")/.."
change=$1
intent=$(jq -r --arg c "$change" \
  'select(.change == $c and .stage == "intake") | .intent' factory/ledger.jsonl)

ask() {  # ask <stage> <prompt>: one headless Claude run, its cost goes to the ledger
  local res
  res=$(printf '%s' "$2" | claude -p --permission-mode acceptEdits --output-format json)
  jq -c --arg c "$change" --arg s "$1" \
    '{ts: (now|todate), change: $c, stage: $s, cost_usd: .total_cost_usd, turns: .num_turns}' \
    <<<"$res" >> factory/ledger.jsonl
  jq -r '.result' <<<"$res"
}

# Station 2 · Plan, then you approve
ask plan "Use the openspec-propose skill to plan the change '$change'. Intent: $intent. Write no code."
openspec validate "$change"
if [ "${FACTORY_APPROVE:-}" != auto ]; then
  read -rp "Plan is in openspec/changes/$change. Approve it? [y/N] " ok
  [ "$ok" = y ] || exit 1
fi

# Stations 3 to 5 · Build, Check, Review, up to 3 tries
feedback=""
for attempt in 1 2 3; do
  ask "build#$attempt" "Use the openspec-apply-change skill to implement every task in '$change'. $feedback"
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
