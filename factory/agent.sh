#!/usr/bin/env bash
# One headless agent run on your own login: Claude Code (default) or Codex.
# FACTORY_AGENT=codex switches to Codex. run.sh and review.sh call this.
#
# Usage: factory/agent.sh <change> <stage> <mode>
#   The prompt comes on stdin, the final answer goes to stdout.
#   mode "edit":   may edit files and run the allowed commands (Plan, Build)
#   mode "review": read-only; the answer is the JSON verdict (Review)
# Each run appends one line to factory/ledger.jsonl.
set -euo pipefail
cd "$(dirname "$0")/.."
change=$1 stage=$2 mode=$3
agent=${FACTORY_AGENT:-claude}

case "$agent" in
  claude)
    if [ "$mode" = review ]; then
      res=$(claude -p --model opus --allowedTools "Read,Grep,Glob" --output-format json)
    else
      res=$(claude -p --permission-mode acceptEdits --output-format json)
    fi
    # total_cost_usd is Claude Code's own estimate (on a subscription, nothing is billed per call)
    jq -c --arg c "$change" --arg s "$stage" \
      '{ts: (now|todate), change: $c, stage: $s, agent: "claude",
        cost_usd: .total_cost_usd, estimate: true, turns: .num_turns}' \
      <<<"$res" >> factory/ledger.jsonl
    jq -r '.result' <<<"$res"
    ;;
  codex)
    last=$(mktemp)
    trap 'rm -f "$last"' EXIT
    if [ "$mode" = review ]; then
      events=$(factory/codex.sh exec --sandbox read-only \
                 --output-schema factory/verdict.schema.json --json -o "$last" -)
    else
      events=$(factory/codex.sh exec --sandbox workspace-write --json -o "$last" -)
    fi
    # Codex reports tokens per turn, but no dollar cost.
    jq -sc --arg c "$change" --arg s "$stage" \
      '[.[] | select(.type == "turn.completed") | .usage] as $u
       | {ts: (now|todate), change: $c, stage: $s, agent: "codex",
          tokens_in: ($u | map(.input_tokens // 0) | add),
          tokens_out: ($u | map(.output_tokens // 0) | add),
          cost_usd: null}' \
      <<<"$events" >> factory/ledger.jsonl
    if [ "$mode" = review ]; then
      jq -c . "$last" 2>/dev/null || cat "$last"  # one line, like Claude's last line
    else
      cat "$last"
    fi
    ;;
  *)
    echo "FACTORY_AGENT must be claude or codex, not '$agent'" >&2
    exit 2
    ;;
esac
