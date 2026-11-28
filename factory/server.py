"""factory/server.py: the factory's web API. The dashboard talks to this and nothing else.

Run it from the repo root:  uv run uvicorn factory.server:app --port 8100
(no --reload: a reload would kill a build halfway through).

The page never holds a key. This process does: the worker reads
OPENROUTER_API_KEY from here, and every model call goes through OpenRouter.
"""

import json
import os
from collections.abc import AsyncIterator
from typing import Any

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from factory import llm, worker

app = FastAPI(title="Pocket Factory")


class NewChange(BaseModel):
    name: str = Field(pattern=worker.NAME.pattern, max_length=60, examples=["add-due-dates"])
    intent: str = Field(min_length=1, max_length=2000)


@app.get("/api/changes")
def list_changes() -> list[dict[str, Any]]:
    return worker.changes()


@app.post("/api/changes", status_code=202)
def open_change(body: NewChange, background: BackgroundTasks) -> dict[str, str]:
    if any(c["name"] == body.name for c in worker.changes()):
        raise HTTPException(409, f"There is already a change named {body.name}")
    claim(body.name)
    background.add_task(worker.open_change, body.name, body.intent)
    return {"change": body.name, "status": "opening"}


@app.post("/api/changes/{name}/run")
def run(name: str, background: BackgroundTasks) -> dict[str, str]:
    change = known(name)
    if change["status"] not in ("open", "awaiting-approval", "failed"):
        raise HTTPException(409, f"{name} is {change['status']}: nothing to plan right now")
    if not change["worktree"]:
        raise HTTPException(409, f"{name} was opened with factory/new.sh. Drive it with factory/run.sh.")
    needs_api_key()
    claim(name)
    background.add_task(worker.run_change, name)  # the slow part
    return {"change": name, "status": "queued"}  # answer right away


@app.post("/api/changes/{name}/approve")
def approve(name: str, background: BackgroundTasks) -> dict[str, str]:
    """Your plan approval, the first human gate. The second is merging."""
    change = known(name)
    if change["status"] not in ("awaiting-approval", "failed"):
        raise HTTPException(409, f"{name} is {change['status']}: there is no plan waiting")
    needs_api_key()
    claim(name)
    background.add_task(worker.build_change, name)
    return {"change": name, "status": "queued"}


@app.get("/api/spend")
def spend() -> dict[str, Any]:
    """OpenRouter's own record of what this key has spent, and how much is left."""
    needs_api_key()
    try:
        return llm.key_spend()
    except Exception as err:
        raise HTTPException(502, f"Couldn't ask OpenRouter: {err!r}") from err


@app.get("/api/changes/{name}/ledger")
def ledger(name: str) -> list[dict[str, Any]]:
    known(name)
    return worker.ledger(name)


@app.get("/api/changes/{name}/events")
def events(name: str) -> StreamingResponse:
    """Server-Sent Events: one `data:` line per step, for as long as the page stays open."""
    known(name)

    async def stream() -> AsyncIterator[str]:
        async for event in worker.events(name):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


def known(name: str) -> dict[str, Any]:
    for change in worker.changes():
        if change["name"] == name:
            return change
    raise HTTPException(404, f"No change named {name}")


def claim(name: str) -> None:
    if not worker.claim(name):
        raise HTTPException(409, f"{name} is already running")


def needs_api_key() -> None:
    if not os.environ.get("OPENROUTER_API_KEY"):
        raise HTTPException(
            400,
            "Set OPENROUTER_API_KEY in the factory server's environment and restart it. "
            "Level 5 runs on an OpenRouter key, billed per token, not on your claude.ai login.",
        )
