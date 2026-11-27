#!/usr/bin/env bash
# Station 5 · Review. Every reviewer must answer GO.
# Usage: factory/review.sh add-due-dates
set -uo pipefail
cd "$(dirname "$0")/.."
change=$1
gate=PASS
git add -N .   # new files show up in the diff (nothing is staged)

for r in spec security quality; do
  # Prompt = reviewer instructions (frontmatter stripped) + change + diff.
  # Sent on stdin: a big diff as an argument can hit the OS length limit.
  res=$( { sed '1,/^---$/d' ".claude/agents/$r-reviewer.md"
           echo "Change folder: openspec/changes/$change"
           echo "Diff:"; git diff main; } |
         claude -p --model opus --allowedTools "Read,Grep,Glob" --output-format json )

  verdict=$(jq -r '.result' <<<"$res" | tail -n 1)
  decision=$(jq -r '.decision' <<<"$verdict" 2>/dev/null) || decision=ERROR
  echo "$r: $decision"
  [ "$decision" = GO ] || { gate=FAIL; jq . <<<"$verdict" 2>/dev/null; }

  jq -c --arg c "$change" --arg r "$r" --arg d "$decision" \
    '{ts: (now|todate), change: $c, stage: "review", reviewer: $r,
      result: $d, cost_usd: .total_cost_usd}' <<<"$res" >> factory/ledger.jsonl
done

echo "$gate"
[ "$gate" = PASS ]
