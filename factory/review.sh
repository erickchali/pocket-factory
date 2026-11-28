#!/usr/bin/env bash
# Station 5 · Review. Every reviewer must answer GO.
# Usage: factory/review.sh add-due-dates
set -uo pipefail
cd "$(dirname "$0")/.."
change=$1

# In GitHub Actions or on a server (FACTORY_REVIEW_VIA=openrouter): one OpenRouter
# call per reviewer, each from the model family set in factory/llm.py.
if [ "${FACTORY_REVIEW_VIA:-}" = openrouter ]; then
  echo "Reviewing through OpenRouter"
  exec uv run python -m factory.review "$change"
fi
# On your laptop: your own login, through factory/agent.sh. Claude Code by
# default, Codex with FACTORY_AGENT=codex. Every reviewer uses the same family.
echo "Reviewing with ${FACTORY_AGENT:-claude} on your login"

gate=PASS
git add -N .   # new files show up in the diff (nothing is staged)

for r in spec security quality; do
  # Prompt = reviewer instructions (frontmatter stripped) + change + diff.
  # Sent on stdin: a big diff as an argument can hit the OS length limit.
  verdict=$( { sed '1,/^---$/d' ".claude/agents/$r-reviewer.md"
               echo "Change folder: openspec/changes/$change"
               echo "Diff:"; git diff main; } |
             factory/agent.sh "$change" "review:$r" review | tail -n 1 )

  decision=$(jq -r '.decision' <<<"$verdict" 2>/dev/null) || decision=ERROR
  [ -n "$decision" ] && [ "$decision" != null ] || decision=ERROR
  echo "$r: $decision"
  [ "$decision" = GO ] || { gate=FAIL; jq . <<<"$verdict" 2>/dev/null; }

  jq -nc --arg c "$change" --arg r "$r" --arg d "$decision" \
    '{ts: (now|todate), change: $c, stage: ("review:" + $r), result: $d}' >> factory/ledger.jsonl
done

echo "$gate"
[ "$gate" = PASS ]
