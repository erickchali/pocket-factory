from fastapi.testclient import TestClient


def test_new_task_starts_not_done(client: TestClient) -> None:
    res = client.post("/tasks", json={"title": "Buy milk"})

    assert res.status_code == 201
    assert res.json() == {"id": 1, "title": "Buy milk", "done": False}


def test_empty_title_is_rejected(client: TestClient) -> None:
    res = client.post("/tasks", json={"title": ""})

    assert res.status_code == 422
    assert client.get("/tasks").json() == []


def test_tasks_are_listed_in_the_order_they_were_created(client: TestClient) -> None:
    client.post("/tasks", json={"title": "First"})
    client.post("/tasks", json={"title": "Second"})

    titles = [t["title"] for t in client.get("/tasks").json()]

    assert titles == ["First", "Second"]


def test_a_task_can_be_marked_done(client: TestClient) -> None:
    task_id = client.post("/tasks", json={"title": "Buy milk"}).json()["id"]

    res = client.patch(f"/tasks/{task_id}", json={"done": True})

    assert res.status_code == 200
    assert res.json()["done"] is True


def test_marking_a_missing_task_done_is_404(client: TestClient) -> None:
    res = client.patch("/tasks/999", json={"done": True})

    assert res.status_code == 404
