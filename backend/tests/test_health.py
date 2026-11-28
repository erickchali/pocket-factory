from collections.abc import Iterator
from pathlib import Path

from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine

from app.db import get_session
from app.main import app


def test_health_is_ok_when_the_database_answers(client: TestClient) -> None:
    res = client.get("/health")

    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_health_is_unavailable_when_the_database_cannot_connect(
    client: TestClient, tmp_path: Path
) -> None:
    broken = create_engine(f"sqlite:///{tmp_path / 'missing' / 'tasks.db'}")

    def broken_session() -> Iterator[Session]:
        with Session(broken) as session:
            yield session

    app.dependency_overrides[get_session] = broken_session

    res = client.get("/health")

    assert res.status_code == 503
    assert res.json() == {"status": "unavailable"}


def test_health_check_leaves_tasks_unchanged(client: TestClient) -> None:
    client.post("/tasks", json={"title": "Buy milk"})

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    tasks = client.get("/tasks").json()
    assert [(t["title"], t["done"]) for t in tasks] == [("Buy milk", False)]


def test_post_to_health_is_405(client: TestClient) -> None:
    res = client.post("/health")

    assert res.status_code == 405


def test_health_is_in_the_openapi_schema(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()

    responses = schema["paths"]["/health"]["get"]["responses"]
    assert set(responses) >= {"200", "503"}
    for code in ("200", "503"):
        ref = responses[code]["content"]["application/json"]["schema"]["$ref"]
        model = schema["components"]["schemas"][ref.rsplit("/", 1)[-1]]
        assert model["properties"]["status"]["type"] == "string"
