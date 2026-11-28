#!/usr/bin/env bash
# Codex with the sandbox settings the factory needs.
#   factory/codex.sh                interactive, for Levels 1 and 2
#   factory/codex.sh exec [args]    headless; factory/agent.sh uses this
#
# Codex's workspace-write sandbox blocks the network and any write outside the
# repo. The gates need both: uv and npm write to their caches, and pip-audit and
# npm audit download vulnerability data.
set -euo pipefail
sandbox=(
  -c "sandbox_workspace_write.network_access=true"
  -c "sandbox_workspace_write.writable_roots=[\"$HOME/.cache/uv\",\"$HOME/.npm\"]"
)
if [ "${1:-}" = exec ]; then
  shift
  exec codex exec "${sandbox[@]}" "$@"
fi
exec codex "${sandbox[@]}" --sandbox workspace-write "$@"
