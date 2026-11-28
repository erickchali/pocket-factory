# Optional, for Levels 1 to 4: send `claude` and `claude -p` through OpenRouter
# instead of your claude.ai login. Source it in the shell you'll work in:
#
#   export OPENROUTER_API_KEY=sk-or-...
#   source factory/openrouter.sh
#
# Then /status inside `claude` should show the OpenRouter base URL. Close the
# shell (or open a new one) to go back to your login. These are the same
# settings the worker (factory/worker.py) and factory.yml use.

if [ -z "${OPENROUTER_API_KEY:-}" ]; then
  echo "Set OPENROUTER_API_KEY first." >&2
  return 1 2>/dev/null || exit 1
fi
export ANTHROPIC_BASE_URL="https://openrouter.ai/api"  # not /api/v1: Claude Code adds /v1/messages
export ANTHROPIC_AUTH_TOKEN="$OPENROUTER_API_KEY"
export ANTHROPIC_API_KEY=""                            # must be empty, or Claude Code sends it instead
export ANTHROPIC_DEFAULT_OPUS_MODEL="anthropic/claude-opus-5.5"
export ANTHROPIC_DEFAULT_SONNET_MODEL="anthropic/claude-sonnet-5.5"
export ANTHROPIC_DEFAULT_HAIKU_MODEL="anthropic/claude-haiku-5.5"
echo "claude now runs through OpenRouter in this shell."
