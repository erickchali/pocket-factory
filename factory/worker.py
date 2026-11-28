"""factory/worker.py: runs the stations for one change. Level 5's run.sh.

server.py hands it jobs. Each change gets its own git worktree in .worktrees/,
so your own checkout is never touched. Plan and Build run on the Claude Agent
SDK (Claude Code's loop as a library), which loads this repo's CLAUDE.md,
skills and .claude/settings.json, so the Stop hook still runs check.sh. Check
runs factory/check.sh, Review sends each reviewer to llm.review(), and every
step goes to the ledger and to the live event stream the dashboard watches.

Every model call goes through OpenRouter, on the one key in OPENROUTER_API_KEY.
"""

import asyncio
import json
import os
import re
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    ToolUseBlock,
    query,
)

from factory import llm

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "factory" / "ledger.jsonl"
WORKTREES = ROOT / ".worktrees"
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_ATTEMPTS = 3
BUILD_MODEL = os.environ.get("FACTORY_BUILD_MODEL") or "anthropic/claude-opus-5.5"  # an OpenRouter model id
# A soft cap per plan or build run, checked against Claude Code's own cost estimate.
# The hard cap is the credit limit on your OpenRouter key.
BUDGET_USD = float(os.environ.get("FACTORY_MAX_BUDGET_USD") or "5")
SKIP_FULL_TEXT = ("uv.lock", "package-lock.json", "openapi.json", "schema.ts")
MAX_FILE_CHARS = 40_000

Event = dict[str, Any]


class StageFailed(Exception):
    pass


# ---------- the ledger: the same factory/ledger.jsonl the shell scripts write ----------


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def ledger(change: str | None = None) -> list[Event]:
    if not LEDGER.exists():
        return []
    rows = [json.loads(line) for line in LEDGER.read_text().splitlines() if line.strip()]
    return [r for r in rows if change is None or r.get("change") == change]


def record(change: str, stage: str, **fields: Any) -> None:
    """One ledger row, which is also one live event."""
    row = {"ts": now(), "change": change, "stage": stage, **fields}
    with LEDGER.open("a") as f:
        f.write(json.dumps(row) + "\n")
    emit(change, stage=stage, **fields)


def changes() -> list[Event]:
    out: dict[str, Event] = {}
    for row in ledger():
        c = out.setdefault(
            row["change"],
            {"name": row["change"], "intent": "", "status": "open", "cost_usd": 0.0},
        )
        if row.get("stage") == "intake" and row.get("intent"):
            c["intent"] = row["intent"]
        if "status" in row:
            c["status"] = row["status"]
        c["cost_usd"] += row.get("cost_usd") or 0
    for c in out.values():
        c["cost_usd"] = round(c["cost_usd"], 4)
        c["worktree"] = (WORKTREES / c["name"]).is_dir()
        c["busy"] = c["name"] in _busy
    return list(out.values())


# ---------- live events: kept in memory, streamed to the page by server.py ----------

_history: dict[str, list[Event]] = defaultdict(list)
_listeners: dict[str, set[asyncio.Queue[Event]]] = defaultdict(set)


def emit(change: str, **event: Any) -> None:
    event = {"ts": now(), **event}
    _history[change].append(event)
    for q in _listeners[change]:
        q.put_nowait(event)


async def events(change: str) -> AsyncIterator[Event]:
    q: asyncio.Queue[Event] = asyncio.Queue()
    _listeners[change].add(q)
    try:
        for event in list(_history[change]):
            yield event
        while True:
            yield await q.get()
    finally:
        _listeners[change].discard(q)


# ---------- one job per change at a time ----------

_busy: set[str] = set()


def claim(change: str) -> bool:
    """Called by server.py before it schedules a job, so a double click can't start two."""
    if change in _busy:
        return False
    _busy.add(change)
    return True


@asynccontextmanager
async def job(change: str) -> AsyncIterator[None]:
    try:
        yield
    except Exception as err:  # a background job has nobody to raise to: record it instead
        record(change, "error", status="failed", note=str(err)[-3000:])
    finally:
        _busy.discard(change)


# ---------- the stations ----------


async def open_change(name: str, intent: str) -> None:
    """Station 1 · Intake: a branch and worktree of its own, plus the OpenSpec folder."""
    wt = WORKTREES / name
    async with job(name):
        record(name, "intake", intent=intent, status="opening")
        await must(ROOT, "git", "worktree", "add", "-b", f"change/{name}", str(wt), "main")
        await must(wt, "openspec", "new", "change", name)
        emit(name, stage="intake", note="installing frontend packages in the worktree")
        await must(wt / "frontend", "npm", "ci", "--no-audit", "--no-fund")
        record(name, "intake", status="open")


async def run_change(name: str) -> None:
    """Station 2 · Plan. Stops at your approval."""
    wt = WORKTREES / name
    async with job(name):
        intents = [r["intent"] for r in ledger(name) if r.get("stage") == "intake" and r.get("intent")]
        record(name, "plan", status="planning")
        await agent(
            name,
            "plan",
            wt,
            f"Use the openspec-propose skill to plan the change '{name}'. "
            f"Intent: {intents[0] if intents else name}. Write no code.",
        )
        await must(wt, "openspec", "validate", name, "--no-interactive")
        record(
            name,
            "plan",
            status="awaiting-approval",
            note=f"Read the plan in .worktrees/{name}/openspec/changes/{name}, then approve it.",
        )


async def build_change(name: str) -> None:
    """Stations 3 to 6 · Build, Check, Review, up to 3 tries, then Ship."""
    wt = WORKTREES / name
    async with job(name):
        if not (wt / "openspec" / "changes" / name / "tasks.md").exists():
            raise StageFailed("There is no tasks.md yet. Plan the change first.")
        feedback = ""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            stage = f"build#{attempt}"
            record(name, stage, status="building")
            await agent(
                name,
                stage,
                wt,
                f"Use the openspec-apply-change skill to implement every task in '{name}'. {feedback}",
            )

            # The builder may never change the referee. A deterministic check, not a promise:
            # YOUR checkout's factory/guard.sh, run against the worktree.
            code, out = await sh(wt, str(ROOT / "factory" / "guard.sh"), str(wt))
            if code != 0:
                raise StageFailed(out)

            code, out = await sh(wt, "factory/check.sh")
            record(
                name,
                "check",
                attempt=attempt,
                result="PASS" if code == 0 else "FAIL",
                note=out.strip().splitlines()[-1] if out.strip() else "",
            )
            if code != 0:
                feedback = f"The last attempt failed these gates. Fix every item:\n{out[-6000:]}"
                continue

            verdicts = await review(name, wt)
            if all(v["decision"] == "GO" for v in verdicts):
                await ship(name, wt)
                return
            failed = [
                {"reviewer": v["reviewer"], "reasons": v["reasons"]}
                for v in verdicts
                if v["decision"] != "GO"
            ]
            feedback = "The reviewers said NOGO. Fix every item:\n" + json.dumps(failed, indent=2)
        record(
            name,
            "build",
            status="failed",
            note=f"{MAX_ATTEMPTS} tries failed. Your turn: read the ledger and .worktrees/{name}.",
        )


async def review(name: str, wt: Path) -> list[Event]:
    """Station 5 · Review: one API call per reviewer, all three at once."""
    await must(wt, "git", "add", "-N", ".")  # new files show up in the diff (nothing is staged)
    _, diff = await sh(wt, "git", "diff", "main")
    _, changed = await sh(wt, "git", "diff", "--name-only", "main")
    files = "\n\n".join(
        file_block(wt, p)
        for p in changed.splitlines()
        if (wt / p).is_file() and not p.endswith(SKIP_FULL_TEXT)
    )
    plan_dir = wt / "openspec" / "changes" / name
    plan = "\n\n".join(file_block(wt, str(p.relative_to(wt))) for p in sorted(plan_dir.rglob("*.md")))

    async def one(reviewer: str) -> Event:
        # Instructions come from YOUR checkout, not the worktree the builder worked in.
        md = (ROOT / ".claude" / "agents" / f"{reviewer}-reviewer.md").read_text()
        instructions = md.split("---", 2)[2].strip() if md.startswith("---") else md
        prompt = (
            f"{instructions}\n\n"
            "In this mode you can't open files: the change, the diff and the full text "
            "of every changed file are below.\n\n"
            f"<change>\n{plan}\n</change>\n\n<diff>\n{diff}\n</diff>\n\n"
            f"<changed_files>\n{files}\n</changed_files>"
        )
        v = await asyncio.to_thread(llm.review, reviewer, prompt)
        record(
            name,
            f"review:{reviewer}",
            result=v["decision"],
            model=v["model"],
            tokens_in=v["tokens_in"],
            tokens_out=v["tokens_out"],
            cost_usd=v["cost_usd"],
            reasons=[] if v["decision"] == "GO" else v["reasons"],
        )
        return v

    return list(await asyncio.gather(*(one(r) for r in llm.REVIEWERS)))


async def ship(name: str, wt: Path) -> None:
    """Station 6 · Ship: commit, and open a pull request only if there's somewhere to push."""
    await must(wt, "git", "add", "-A")
    await must(wt, "git", "commit", "-m", f"feat: {name}")
    code, _ = await sh(wt, "git", "remote", "get-url", "origin")
    if code != 0:
        record(
            name,
            "ship",
            status="ready",
            note=f"Committed on branch change/{name}. No git remote, so no pull request: "
            f"read `git diff main...change/{name}` and merge it yourself.",
        )
        return
    await must(wt, "git", "push", "-u", "origin", "HEAD")
    url = await must(wt, "gh", "pr", "create", "--fill")
    record(name, "ship", status="pr-open", pr=url.strip())


# ---------- the two ways the worker gets things done ----------


def through_openrouter() -> dict[str, str]:
    """Environment that points Claude Code (inside the Agent SDK) at OpenRouter.

    From OpenRouter's Claude Code guide. Claude Code adds /v1/messages to the base
    URL itself, so it is /api, not /api/v1.
    """
    key = os.environ["OPENROUTER_API_KEY"]
    return {
        "ANTHROPIC_BASE_URL": "https://openrouter.ai/api",
        "ANTHROPIC_AUTH_TOKEN": key,
        "ANTHROPIC_API_KEY": "",  # must be empty, or Claude Code sends it instead
        # Claude Code asks for models by role. Map each role to an OpenRouter id.
        "ANTHROPIC_DEFAULT_OPUS_MODEL": BUILD_MODEL,
        "ANTHROPIC_DEFAULT_SONNET_MODEL": "anthropic/claude-sonnet-5.5",
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": "anthropic/claude-haiku-5.5",
        # The builder has a shell and can read its environment: it gets the key
        # once, in the variable Claude Code needs, and nowhere else.
        "OPENROUTER_API_KEY": "",
    }


async def agent(name: str, stage: str, wt: Path, prompt: str) -> None:
    """One Claude Agent SDK run: the same loop as `claude -p`, as a library."""
    options = ClaudeAgentOptions(
        cwd=wt,
        model="opus",  # the role; through_openrouter() says which model plays it
        permission_mode="acceptEdits",
        setting_sources=["project"],  # CLAUDE.md, .claude/settings.json (+ Stop hook), skills
        skills="all",
        max_budget_usd=BUDGET_USD,
        env=through_openrouter(),
    )
    result: ResultMessage | None = None
    async for message in query(prompt=prompt, options=options):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, ToolUseBlock):
                    emit(name, stage=stage, note=describe(block))
        elif isinstance(message, ResultMessage):
            result = message
    if result is None:
        raise StageFailed(f"{stage}: the agent ended without a result")
    # total_cost_usd is Claude Code's own estimate. OpenRouter's bill is the real number:
    # the dashboard shows it, from llm.key_spend().
    record(
        name,
        stage,
        result=result.subtype,
        turns=result.num_turns,
        cost_usd=result.total_cost_usd,
        estimate=True,
    )
    if result.is_error:
        raise StageFailed(f"{stage}: {result.subtype}")


async def sh(cwd: Path, *cmd: str) -> tuple[int, str]:
    proc = await asyncio.create_subprocess_exec(
        *cmd, cwd=cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
    )
    out, _ = await proc.communicate()
    return proc.returncode or 0, out.decode(errors="replace")


async def must(cwd: Path, *cmd: str) -> str:
    code, out = await sh(cwd, *cmd)
    if code != 0:
        raise StageFailed(f"`{' '.join(cmd)}` failed:\n{out[-3000:]}")
    return out


def describe(block: ToolUseBlock) -> str:
    detail = next(
        (str(block.input[k]) for k in ("command", "file_path", "skill", "pattern") if k in block.input), ""
    )
    return f"{block.name} {detail}".strip()[:300]


def file_block(wt: Path, path: str) -> str:
    text = (wt / path).read_text(errors="replace")
    if len(text) > MAX_FILE_CHARS:
        text = text[:MAX_FILE_CHARS] + "\n… (cut: file too long)"
    return f'<file path="{path}">\n{text}\n</file>'
