# Pocket Factory: the guide

For you, and for any new Claude session you start in this repo. Read this
first. `README.md` has the commands to run each level; this file explains what
the repo is, why it's built this way, and where things stand.

**Starting a new session?** Open it in this folder (`~/personal/pocket-factory`)
and paste something like:

> I'm continuing work on this repo. Read docs/GUIDE.md and README.md first.
> Locally I use my own subscription (Claude Code, or Codex with FACTORY_AGENT=codex);
> deployed runs use OpenRouter. There is
> no git remote: don't add one or push anywhere unless I ask. Today I want to …

---

## 1. What this is

A personal software factory. A ticket goes in, and tested, reviewed code comes
out as a commit (or a pull request, once there's a remote). The repo also holds
a deliberately tiny app for the factory to work on, so you can watch it run.

It grew out of a conversation about the CareLinx factory at work (carelinx-factory
and factory-reviewer), shrunk to one repo and one person. A visual explainer of
the design lives at https://claude.ai/artifact/6jMW8pWkj48XRfG7HRRLTr (private to
your account; a Claude session on the same account can read it with the
Artifact tool).

### The mental model

- **Seven stations** every change passes through: 1 Intake, 2 Plan, 3 Build,
  4 Check, 5 Review, 6 Ship, 7 Archive.
- **Three kinds of gate:**
  - Machine gates: `factory/check.sh`, 11 deterministic checks.
  - AI gates: three read-only reviewers that answer GO or NOGO.
  - Human gates: you approve the plan, and you merge.
- **Unclear means fail.** A refusal, a timeout, bad JSON or a missing tool
  counts as a failure, never as a pass.
- **Five levels**, each adding automation on top of the last:

  | Level | Name | What it adds |
  |---|---|---|
  | 1 | Manual line | You drive with the OpenSpec skills; `check.sh` keeps you honest |
  | 2 | Gates that bite | The Stop hook and the reviewers |
  | 3 | Same gates in CI | `ci.yml` runs `check.sh` on every PR |
  | 4 | The conveyor | `run.sh`: one command from plan to PR |
  | 5 | Control room | The server, the worker and the dashboard |

---

## 2. The map

```
pocket-factory/
├── backend/        THE APP: tasks API (FastAPI, SQLModel, pytest, ruff, mypy; uv)
├── frontend/       THE APP: tasks page (React, Vite, vitest, eslint, tsc)
│                   src/api/schema.ts + openapi.json are generated: npm run gen:api
├── AGENTS.md       rules for the BUILDER (the agent that changes the app), Claude Code or Codex
├── CLAUDE.md       just "@AGENTS.md", so Claude Code loads the same rules
├── .claude/        Claude Code: settings.json (allow/deny + Stop hook), skills/,
│                   agents/ (the three reviewers' instructions), commands/
├── .agents/skills/ Codex: the OpenSpec skills and the tdd skill
├── .codex/         Codex: hooks.json (the same Stop hook)
├── openspec/       config.yaml (stack + plan rules), specs/ (how the app works today),
│                   changes/ (one folder per change in flight)
├── factory/        the machinery: shell scripts (Levels 1–4) + server/worker/llm (Level 5)
├── dashboard/      Level 5 control room (React)
├── .github/workflows/  ci.yml (gates on PRs), factory.yml (ticket in, PR out)
├── pyproject.toml  the FACTORY's Python deps (separate from backend/pyproject.toml)
└── docs/GUIDE.md   this file
```

The app and the factory have separate dependency files on purpose, and the
builder is not allowed to edit the factory (see section 6).

### Files by station

| Station | Files |
|---|---|
| 1 Intake | `factory/new.sh` (laptop) or `worker.open_change` (Level 5) |
| 2 Plan | `openspec/config.yaml` and the `openspec-propose` skill, which write `openspec/changes/<name>/` |
| 3 Build | `AGENTS.md` and the `tdd` skill, which change `backend/` and `frontend/`. Then `factory/guard.sh` checks the factory wasn't touched |
| 4 Check | `factory/check.sh`, plus `factory/stop-gate.sh` (the Stop hook, wired in both `.claude/settings.json` and `.codex/hooks.json`) |
| 5 Review | `.claude/agents/*-reviewer.md`, run by `review.sh` (laptop) or `llm.py` via `review.py` / `worker.py` (deployed) |
| 6 Ship | `run.sh` or `worker.ship`: commit, then push and open a PR only if a remote exists |
| 7 Archive | `/opsx:archive <name>` folds the change into `openspec/specs/` |

### Created at runtime (not in git)

| Path | What it is |
|---|---|
| `factory/ledger.jsonl` | One JSON line per step: `ts`, `change`, `stage`, plus `status`, `result`, `cost_usd`… |
| `.worktrees/<change>/` | The Level 5 worker's private checkout per change, on branch `change/<name>` |
| `.venv/`, `backend/.venv/`, `node_modules/` | Installed dependencies |
| `backend/tasks.db` | The app's SQLite database |

---

## 3. Two setups, same code

| | On your laptop (Levels 1–4) | Deployed (Level 5 app, or `factory.yml` in GitHub Actions) |
|---|---|---|
| Signs in with | your Claude login, or your ChatGPT plan through Codex | one OpenRouter key |
| Costs | your plan's usage limits | per token, from OpenRouter credits |
| Builder | Claude via `claude -p`, or GPT via `codex exec` (`FACTORY_AGENT=codex`) | Claude, via Claude Code pointed at OpenRouter |
| Reviewers | ×3, from the same family as your login | spec: Claude · security: Gemini · quality: GPT (configurable) |

A subscription only covers its own company's models, so reviews from several
model families happen only in the deployed setup.

### One switch for the local agent

`factory/agent.sh` is the only place that knows how to run each agent
headless. `run.sh` and `review.sh` call it, and `FACTORY_AGENT` picks the agent:

| | Claude Code (default) | Codex (`FACTORY_AGENT=codex`) |
|---|---|---|
| Plan and Build | `claude -p --permission-mode acceptEdits --output-format json` | `factory/codex.sh exec --sandbox workspace-write --json -o <file> -` |
| Review | `claude -p --model opus --allowedTools Read,Grep,Glob` | `factory/codex.sh exec --sandbox read-only --output-schema factory/verdict.schema.json` |
| Rules file | `CLAUDE.md`, which imports `AGENTS.md` | `AGENTS.md` |
| Skills | `.claude/skills/`, `/opsx:*` | `.agents/skills/`, `$openspec-*` |
| Stop hook | `.claude/settings.json` | `.codex/hooks.json` (only once you trust the project) |
| Keeps the builder out of the factory | `settings.json` deny rules, then `guard.sh` | `guard.sh` only |
| Ledger | Claude Code's cost estimate | tokens, no dollars |

### How the deployed setup reaches OpenRouter

- **Builder (Plan and Build):** the Claude Agent SDK runs Claude Code, which
  only reads `ANTHROPIC_*` settings. `worker.through_openrouter()` sets:
  - `ANTHROPIC_BASE_URL=https://openrouter.ai/api`
  - `ANTHROPIC_AUTH_TOKEN=<OpenRouter key>`
  - `ANTHROPIC_API_KEY=""` (must be empty)
  - `ANTHROPIC_DEFAULT_{OPUS,SONNET,HAIKU}_MODEL`, mapping each role to an
    OpenRouter model id

  `factory.yml` sets the same values for `claude -p` in CI.
- **Reviewers:** `factory/llm.py` makes one OpenAI-format call per reviewer to
  `https://openrouter.ai/api/v1`, using the `openai` library. Each call:
  - asks for a JSON verdict (structured outputs) with high reasoning effort;
  - sets `provider.require_parameters`, so only providers that honor the
    schema serve it;
  - reads the cost from `usage.cost`.
- **Real spend:** `llm.key_spend()` calls `GET /api/v1/key`. The dashboard
  shows it next to the ledger total.

### Which review path runs

| Where | Path |
|---|---|
| Laptop: `review.sh` | `factory/agent.sh` in review mode: Claude Code or Codex, read-only, on your login |
| CI: `factory.yml` sets `FACTORY_REVIEW_VIA=openrouter` | `review.sh` hands off to `python -m factory.review`, the same code the worker uses |
| Level 5 app | Always OpenRouter |

---

## 4. Reference

### Environment variables

All of them are listed, with their defaults, in `.env.example`. Only the
Level 5 server reads `.env`: start it with `uv run --env-file .env …`. The
laptop scripts don't read it, on purpose: they stay on your subscription, and
the local agent never sees the OpenRouter key.

| Variable | Set where | Purpose | Default |
|---|---|---|---|
| `OPENROUTER_API_KEY` | server env; CI secret | the one key for deployed runs | none (server refuses to run without it) |
| `FACTORY_AGENT` | your shell (laptop) | `codex` makes `run.sh` and `review.sh` use Codex | `claude` |
| `FACTORY_REVIEW_VIA` | CI (`factory.yml`) | `openrouter` switches `review.sh` to OpenRouter | unset: `claude -p` |
| `FACTORY_SPEC_MODEL` | server env; repo variable | spec reviewer model | `anthropic/claude-opus-5.5` |
| `FACTORY_SECURITY_MODEL` | same | security reviewer model | `google/gemini-4-argon` |
| `FACTORY_QUALITY_MODEL` | same | quality reviewer model | `openai/gpt-5.6-sol` |
| `FACTORY_BUILD_MODEL` | server env | OpenRouter id for Claude Code's "opus" role | `anthropic/claude-opus-5.5` |
| `FACTORY_MAX_BUDGET_USD` | server env | soft cap per plan/build run (Claude Code's estimate) | `5` |
| `FACTORY_APPROVE` | CI | `auto` skips the plan approval in `run.sh` | unset |
| `DATABASE_URL` | backend | the app's database | `sqlite:///./tasks.db` |

### Ports

| Port | Service |
|---|---|
| 8000 | tasks API |
| 5173 | tasks page |
| 8100 | factory server |
| 5174 | dashboard |

### Factory server endpoints (`factory/server.py`)

| Endpoint | What it does |
|---|---|
| `GET /api/changes` | list changes with status, cost, worktree |
| `POST /api/changes` `{name, intent}` | open a change (worktree, OpenSpec folder, npm ci) |
| `POST /api/changes/{name}/run` | plan it; stops at `awaiting-approval` |
| `POST /api/changes/{name}/approve` | build, check and review up to 3 times, then ship |
| `GET /api/changes/{name}/ledger` | the ledger rows for one change |
| `GET /api/changes/{name}/events` | live steps (Server-Sent Events) |
| `GET /api/spend` | OpenRouter's record of this key's spend |

Statuses move like this: `opening`, `open`, `planning`, `awaiting-approval`,
`building`, then `ready` (committed, no remote) or `pr-open`, with `failed`
reachable from any step.

---

## 5. Decisions and why

| Decision | Why |
|---|---|
| All deployed API calls go through OpenRouter | One key and one bill for every model family. List prices, with no markup on tokens; a 5.5% fee when you buy credits. |
| The builder stays Claude Code | It brings tools, permissions, the Stop hook and skills. OpenRouter only guarantees Claude Code with Claude served by Anthropic. Another family would need its own harness (Codex CLI, Gemini CLI, OpenCode…); only `worker.agent()` and the instructions files would change. |
| Reviewers come from three families | Different blind spots. It's one line each, and costs nothing in complexity. |
| Explicit `FACTORY_REVIEW_VIA` switch, not "key is present" | An OpenRouter key exported on your laptop must never silently start billing. |
| Ledger is `ledger.jsonl`, not SQLite | The shell scripts and the worker share one file. Switch when it grows. |
| One git worktree per change (Level 5) | Your own checkout is never touched, and changes can't collide. |
| The worker fails a build that touched `factory/`, `.claude/`, `dashboard/`, `CLAUDE.md` or `openspec/config.yaml` | The builder must never change its own referee. A deterministic check backs up the deny rules. |
| Reviewer instructions are read from your checkout, not the worktree | Same reason. |
| No remote; `run.sh` and the worker stop after committing | Nothing pushes until you choose to. |
| `factory.yml` passes issue text through `env:`, never inline | Avoids script injection. The label is the first gate, because issue text becomes a prompt for an agent with a shell. |
| TypeScript pinned to 5.9 | `openapi-typescript` and `typescript-eslint` don't support TS 6/7 yet. |
| `httpx2` in the backend tests | Starlette deprecated `httpx` for its test client. |
| The `tdd` skill was written fresh | Keeps work (Sharecare) files out of a personal repo. |
| No Alembic yet | Tables are created at startup. `openspec/config.yaml` says how changes to existing tables must be handled. |
| Locally, Claude Code and Codex are both supported, through one script (`factory/agent.sh`) | Use whichever subscription you have. Everything that makes it a factory (specs, gates, reviews, human gates) doesn't depend on the agent. |
| `AGENTS.md` is the one rulebook; `CLAUDE.md` only imports it | Codex reads `AGENTS.md`; Claude Code follows `@AGENTS.md`. One file, so the two agents can't drift apart. |
| `factory/guard.sh` runs from `main` after every build | Codex has no per-folder edit ban, so the protection must not depend on the agent. Running main's copy means a change branch can't weaken it. |
| `factory/codex.sh` adds network access and the uv/npm caches to Codex's sandbox | Without them `uv run` and the audits fail inside the sandbox (tested here). |
| `stop-gate.sh` answers with `{"decision": "block", "reason": …}` | Both Claude Code and Codex understand that form. Codex has no `$CLAUDE_PROJECT_DIR`, so the script falls back to the git root. |
| The verdict schema is one file, `factory/verdict.schema.json` | Shared by `llm.py` (OpenRouter reviews) and Codex reviews (`--output-schema`). |

---

## 6. Gotchas

- **`.claude/settings.json` binds your own sessions too.** It denies edits to
  `factory/`, `dashboard/` and `.claude/` for every Claude session opened here,
  not just the builder. To change the factory with Claude's help, edit those
  files yourself, or temporarily remove the deny lines and put them back after.
- **`AGENTS.md` is the builder's rulebook, not a guide for maintaining the
  factory.** That's why this guide lives in `docs/`: `AGENTS.md` (through
  `CLAUDE.md` too) is loaded into every build.
- **Codex runs project hooks and `.codex/` config only once you trust the
  project.** The first time, say yes to the trust prompt and approve the hook
  in `/hooks`. Trust is tied to the hook's content, so after editing
  `.codex/hooks.json` you'll need to approve it again.
- **For Codex, start it with `factory/codex.sh`, not `codex`.** Plain `codex`
  in `workspace-write` has no network and can't write to the uv cache, so the
  gates fail inside it.
- **`run.sh` needs the factory committed to `main`.** It runs main's copy of
  `factory/guard.sh`, and refuses to start a build if that copy doesn't exist.
- **The `tdd` skill exists twice**, in `.claude/skills/tdd/` and
  `.agents/skills/tdd/`. Keep the two copies the same. The OpenSpec skills
  are regenerated with `openspec init --tools claude,codex`.
- **The Stop hook runs in your sessions too.** Whenever a session here ends a
  turn with changed files, `check.sh` runs. If a gate is red, Claude is sent
  back once.
- **gitleaks must be installed** (`brew install gitleaks`), or the secrets
  gate always fails. That makes `check.sh` and the Stop hook fail for
  everyone.
- **`ANTHROPIC_API_KEY` in your shell makes `claude -p` bill the API**
  instead of your subscription. Check with `/status`. `OPENROUTER_API_KEY`
  doesn't affect `claude`.
- **The Level 5 worker builds from the `main` commit.** Uncommitted changes in
  your checkout don't reach its worktrees.
- **Don't run the factory server with `--reload`.** A reload kills a build
  halfway through.
- **Build costs in the ledger are Claude Code's estimates** (shown as ≈), and
  `FACTORY_MAX_BUDGET_USD` uses them. The hard cap is the credit limit on the
  OpenRouter key.
- **Open-weight models (e.g. DeepSeek) are served by many providers** at
  different prices and compressions. Your diff goes to whichever one serves
  the call. Use OpenRouter's provider options (`only`, `data_collection`,
  `zdr`) if that matters.
- **Pull requests opened with the default `GITHUB_TOKEN` don't trigger other
  workflows**, so `ci.yml` won't run on the factory's own PRs. Use a GitHub
  App token if you want it to.

---

## 7. Where things stand (2026-11-27)

**Verified:**
- `check.sh`: 10 of 11 gates pass. The secrets gate fails only because
  gitleaks isn't installed.
- The Stop hook's three paths: sends Claude back, lets it stop on the second
  try, lets it stop when nothing changed.
- Factory server smoke tests without a key: open a change, live events, and
  refusals for a bad name, a duplicate change, approving with no plan, and
  running with no key.
- Offline tests of `llm.review`: GO and NOGO verdicts, filtered answers, junk
  JSON and timeouts. A filtered answer, junk JSON or a timeout each become
  ERROR.
- The CI review path (`review.sh` with the switch on, then `review.py`) in a
  throwaway copy.
- The dashboard builds. Lint and type checks pass on all code.
- Codex's sandbox: all of `check.sh` behaves the same inside it with
  `factory/codex.sh`'s settings, tested with `codex sandbox`.
- `agent.sh` and `review.sh` with fake `claude` and `codex` commands:
  - GO passes; NOGO and a crashed agent fail, the crash as ERROR.
  - The right sandbox flags are used.
  - Token rows land in the ledger.
- `guard.sh` from `main`: catches a changed `factory/check.sh` and a new
  `.agents/` file.
- `stop-gate.sh` without `CLAUDE_PROJECT_DIR` (the Codex case) blocks once,
  then lets the agent stop.

**Not verified yet:**
- Any real model call: plan, build or review. The first run is yours.
- Both GitHub workflows (no remote). Action versions and the gitleaks version
  were pinned from memory.
- The dashboard in a browser.
- A real Codex run: whether `$skill` names in `codex exec` prompts trigger
  the skills, and the Stop hook firing inside Codex.

**Open items:**
- [ ] `brew install gitleaks` (and `gh`, if you'll open PRs)
- [ ] Set a git identity in this repo, then
      `git commit --amend --reset-author --no-edit` for the first commit,
      which was made as "pocket-factory bootstrap"
- [ ] Commit everything to `main`. `run.sh` needs `factory/guard.sh` on main, and the Level 5 worker builds from main
- [ ] If you use Codex: trust the project and approve the Stop hook in `/hooks`
- [ ] First real Level 1 run: `factory/new.sh add-due-dates "…"`, then
      `/opsx:propose add-due-dates`
- [ ] Later: create an OpenRouter key just for the factory, with a credit
      limit, and try Level 5

**Ideas not started:**
- Tests for the factory's own Python code
- An optional provider allow-list for reviewers
- Moving the ledger to SQLite
- A GitHub App token so CI runs on the factory's PRs

---

## 8. Where to put new information

Each kind of knowledge has one home, so nothing is written twice:

| What | Where |
|---|---|
| How to run things | `README.md` |
| What this is, the map, decisions, current state | this file. Update section 7 as things change |
| Facts about outside tools and services (APIs, prices, model ids, settings), each with a "last checked" date and sources | `docs/references/<topic>.md` |
| A factory decision too big for one row of the table in section 5 | `docs/decisions/NNNN-short-title.md` (create the folder when the first one is needed), saying what led to it, what you decided, and what it costs you |
| How the APP behaves, and why each app change was made | `openspec/specs/` and `openspec/changes/<name>/design.md`. Not here. |
| Rules for the builder | `CLAUDE.md` only, and kept short: it's loaded into every build |

References so far:

- [references/openrouter.md](references/openrouter.md): both API formats,
  the Claude Code settings, reviewer options, cost and spend endpoints, and
  the models with prices and providers.
- [references/claude-agent-sdk.md](references/claude-agent-sdk.md): the
  options the worker sets and why, how hooks and settings load, and the cost
  caveat.
- [references/codex.md](references/codex.md): `codex exec` flags, the
  sandbox settings the gates need (tested), `AGENTS.md`, skills, hooks and
  trust.
