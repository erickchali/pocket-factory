"""The tasks API: create tasks, list them, mark them done."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, col, select

from app.db import create_db, get_session
from app.models import HealthRead, Task, TaskCreate, TaskRead, TaskUpdate


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    create_db()
    yield


app = FastAPI(title="Tasks API", lifespan=lifespan)
SessionDep = Annotated[Session, Depends(get_session)]


@app.get(
    "/health",
    response_model=HealthRead,
    responses={503: {"model": HealthRead, "description": "Database unavailable"}},
)
def health(session: SessionDep) -> HealthRead | JSONResponse:
    try:
        session.exec(select(1))
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    return HealthRead(status="ok")


@app.get("/tasks", response_model=list[TaskRead])
def list_tasks(session: SessionDep) -> list[Task]:
    return list(session.exec(select(Task).order_by(col(Task.id))).all())


@app.post("/tasks", response_model=TaskRead, status_code=201)
def create_task(body: TaskCreate, session: SessionDep) -> Task:
    task = Task.model_validate(body)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@app.patch("/tasks/{task_id}", response_model=TaskRead)
def update_task(task_id: int, body: TaskUpdate, session: SessionDep) -> Task:
    task = session.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    task.done = body.done
    session.add(task)
    session.commit()
    session.refresh(task)
    return task
