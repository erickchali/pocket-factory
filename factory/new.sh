#!/usr/bin/env bash
# Station 1 · Intake.
# Usage: factory/new.sh add-due-dates "Tasks get an optional due date; overdue ones show in red"
set -euo pipefail
cd "$(dirname "$0")/.."
name=$1 intent=$2

git switch -c "change/$name"
openspec new change "$name"
jq -nc --arg c "$name" --arg i "$intent" \
  '{ts: (now|todate), change: $c, stage: "intake", intent: $i}' >> factory/ledger.jsonl

echo "Change $name opened. Next: plan it (/opsx:propose $name, or factory/run.sh $name)."
