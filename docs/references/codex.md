# Codex CLI: what the factory relies on

**Last checked: 2026-11-27**, with `codex-cli` 0.163.0 on this machine and
Codex's docs at https://learn.chatgpt.com/docs (developers.openai.com/codex
redirects there). Items marked *verified locally* were tried here; the rest
come from the docs.

Used when `FACTORY_AGENT=codex`: by `factory/agent.sh` (headless runs),
`factory/codex.sh` (sandbox settings), `.codex/hooks.json` (Stop hook),
`AGENTS.md` and `.agents/skills/`.

## Headless runs: `codex exec`

| Flag | What the factory uses it for |
|---|---|
| prompt on stdin with `-` | Prompts are sent on stdin, like `claude -p`, so big diffs don't hit argument-length limits |
| `--sandbox read-only` / `workspace-write` | Reviews are read-only; Plan and Build can write to the repo. `codex exec` defaults to read-only |
| `--output-schema <file>` | Reviews must match `factory/verdict.schema.json` |
| `-o <file>` | The final message goes to a file, which is easier than parsing it out of the event stream |
| `--json` | Events on stdout as JSON Lines. Token usage is in `turn.completed` events: `usage.input_tokens`, `cached_input_tokens`, `output_tokens`, `reasoning_output_tokens`. No dollar cost is reported. |
| `-c key=value` | Overrides `~/.codex/config.toml` for one run. `factory/codex.sh` uses it for the sandbox settings |

All of these were checked in `codex exec --help` (*verified locally*).

## The sandbox (*verified locally* with `codex sandbox`)

In `workspace-write`, the network is blocked and writes outside the repo are
denied. That breaks the gates:

- `uv run` fails: "Failed to initialize cache at ~/.cache/uv … Operation not
  permitted".
- `pip-audit` and `npm audit` can't download vulnerability data.

`factory/codex.sh` adds two settings:

```sh
-c sandbox_workspace_write.network_access=true
-c 'sandbox_workspace_write.writable_roots=["$HOME/.cache/uv","$HOME/.npm"]'
```

With them, all of `factory/check.sh` ran inside the sandbox with the same
result as outside. Re-check with:

```sh
codex sandbox -c 'sandbox_mode="workspace-write"' \
  -c 'sandbox_workspace_write.network_access=true' \
  -c "sandbox_workspace_write.writable_roots=[\"$HOME/.cache/uv\",\"$HOME/.npm\"]" \
  -- factory/check.sh
```

## Instructions and skills

- **`AGENTS.md`** is read from the repo root down to the working directory,
  root first. Reading stops at `project_doc_max_bytes`, 32 KiB by default.
  Claude Code gets the same rules through `CLAUDE.md`, which contains just
  `@AGENTS.md`.
- **Skills** live in `.agents/skills/<name>/SKILL.md`. Codex scans every
  directory from the working directory up to the repo root. You invoke one
  with `$name`, or Codex picks it when a task matches the skill's
  description. `openspec init --tools codex` generates the OpenSpec skills
  there (*verified locally*). `run.sh` names skills as `$openspec-propose`
  etc. in its prompts when `FACTORY_AGENT=codex`.

## Hooks

- **Files:** `.codex/hooks.json` for a trusted project. A user-level
  `$CODEX_HOME/hooks.json` and inline `[hooks]` in `config.toml` also exist.
  The format matches Claude Code's:
  `{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "…", "timeout": 600}]}]}}`.
- **Events:** PreToolUse, PermissionRequest, PostToolUse, PreCompact,
  PostCompact, UserPromptSubmit, SubagentStart, SubagentStop, Stop,
  PreModelRequest, PostModelRequest, Interrupt, SessionStart, SessionEnd.
- **What the Stop hook receives on stdin:** `session_id`, `transcript_path`,
  `cwd`, `hook_event_name`, `model`, `turn_id`, `stop_hook_active` and
  `last_assistant_message`.
- **Environment:** commands run in the session's working directory. There is
  no project-dir variable like Claude Code's `$CLAUDE_PROJECT_DIR`, so
  `.codex/hooks.json` finds the script with `$(git rev-parse --show-toplevel)`.
  `factory/stop-gate.sh` falls back to the same.
- **Keeping the agent working:** print `{"decision": "block", "reason": "…"}`
  and exit 0; the reason becomes the agent's next instruction. Exit 2 with
  the reason on stderr is also described. `stop-gate.sh` prints the JSON
  form, which Claude Code understands too. *Not yet seen working in a real
  Codex run.*
- **Trust:** "Non-managed hooks must be reviewed and trusted before they
  run." Review them with `/hooks` in the CLI. Trust is tied to the hook's
  current content, so an edited hook is skipped until you trust it again.
  `--dangerously-bypass-hook-trust` skips trust for one run; the factory
  doesn't use it.
  - Untrusted means the hook just doesn't run. `run.sh` still runs
    `check.sh` itself after every build, so the gate holds anyway.

## Project config and trust

- Codex loads a project's `.codex/` files (config and hooks) only once you
  trust the project. Trust is recorded as `projects.<path>.trust_level` in
  your user config.
- A project's own config can't set `model_provider`, `model_providers` or
  `profiles`; those belong in your user config.

## What Codex doesn't have that Claude Code does (as used here)

- **A per-folder edit ban** like `Edit(factory/**)`. `factory/guard.sh`
  covers it after the fact.
- **A dollar cost per run.** The ledger records tokens for Codex runs.

## Sources

- Hooks: https://learn.chatgpt.com/codex/hooks.md
- Non-interactive mode (`codex exec`): https://learn.chatgpt.com/docs/non-interactive-mode
- Config reference: https://learn.chatgpt.com/docs/config-file/config-reference
- Sandboxing: https://learn.chatgpt.com/codex/sandboxing.md
- AGENTS.md: https://learn.chatgpt.com/codex/agent-configuration/agents-md.md
- Skills: https://learn.chatgpt.com/codex/build-skills.md
- Hook schemas (Stop input/output): https://github.com/openai/codex/tree/main/codex-rs/hooks/schema/generated
