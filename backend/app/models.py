"""The task table, plus the shapes the API accepts and returns."""

from typing import Literal

from sqlmodel import Field, SQLModel


class Task(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(max_length=200)
    done: bool = False


class TaskCreate(SQLModel):
    title: str = Field(min_length=1, max_length=200)


class TaskUpdate(SQLModel):
    done: bool


class TaskRead(SQLModel):
    id: int
    title: str
    done: bool


class HealthRead(SQLModel):
    status: Literal["ok", "unavailable"]
