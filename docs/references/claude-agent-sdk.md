# Claude Agent SDK: what the factory relies on

**Last checked: 2026-11-27**, against the Python reference at
https://code.claude.com/docs/en/agent-sdk/python and the installed package
(`claude-agent-sdk` 0.2.189).

Used by `factory/worker.py` → `agent()`, for the Plan and Build stations at
Level 5.

## What it is

Claude Code's agent loop as a Python library: the same tools, permissions,
hooks and skills as `claude -p`. The package bundles a Claude Code binary, so
no separate install is needed on most platforms.

```python
from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, ToolUseBlock, query

async for message in query(prompt="…", options=ClaudeAgentOptions(…)):
    ...
```

## The options the worker sets

| Option | Value in the worker | Why |
|---|---|---|
| `cwd` | `.worktrees/<change>` | Each change builds in its own git worktree |
| `model` | `"opus"` | A role. `ANTHROPIC_DEFAULT_OPUS_MODEL` (via `env`) says which OpenRouter model plays it |
| `permission_mode` | `"acceptEdits"` | File edits are auto-approved. Bash commands still need an allow rule in `.claude/settings.json`; with no one to ask, anything else is denied. |
| `setting_sources` | `["project"]` | Loads this repo's `CLAUDE.md`, `.claude/settings.json` (allow/deny + the Stop hook) and `.claude/skills`, but not your personal `~/.claude` settings |
| `skills` | `"all"` | Enables every discovered skill (openspec-*, tdd) |
| `max_budget_usd` | `FACTORY_MAX_BUDGET_USD` (default 5) | Soft cap, checked against Claude Code's own cost estimate |
| `env` | `through_openrouter()` | Merged on top of the worker's environment: points Claude Code at OpenRouter, and blanks `OPENROUTER_API_KEY` for the builder's shell |

## Facts from the docs worth remembering

- **Default settings loading:** if `setting_sources` is omitted and `skills`
  isn't set, `query()` loads user, project and local settings, like the CLI.
  If `skills` is set and `setting_sources` isn't, only user and project load.
  The worker sets it explicitly.
- **Hooks:** shell-command hooks from settings files run "when the
  corresponding `setting_sources` entry is enabled". That's how the Stop hook
  (`factory/stop-gate.sh`) runs inside the worker.
- **Messages:** `AssistantMessage` (its `content` holds `ToolUseBlock`s with
  `name` and `input`), then a final `ResultMessage` with `subtype`,
  `is_error`, `num_turns`, `total_cost_usd`, `usage`, `result` and
  `model_usage`.
- **Cost:** "`total_cost_usd` … are client-side estimates, not authoritative
  billing data." It can be `None`.
- **Errors:** `ClaudeSDKError`, `CLINotFoundError`, `ProcessError` (with
  `exit_code` and `stderr`), and `CLIJSONDecodeError`, all importable from
  `claude_agent_sdk`.
- **Auth:** by default, `ANTHROPIC_API_KEY` from the process environment
  (`.env` files are not loaded). The worker replaces this with the OpenRouter
  settings.
- **Policy, from the docs:** "Unless previously approved, Anthropic does not
  allow third party developers to offer claude.ai login or rate limits for
  their products, including agents built on the Claude Agent SDK." That's why
  the deployed factory uses an API key (OpenRouter) and not your subscription.
