"""API tests with TestClient."""
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def _next_weekday_iso(target_weekday: int) -> str:
    today = date.today()
    delta = (target_weekday - today.weekday()) % 7
    if delta == 0:
        delta = 7
    return (today + timedelta(days=delta)).isoformat()


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_users_list():
    r = client.get("/users")
    assert r.status_code == 200
    data = r.json()
    assert "users" in data
    assert isinstance(data["users"], list)


def test_users_create():
    r = client.post("/users", json={"name": "Test User", "email": "test@test.com"})
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "Test User"
    assert data["email"] == "test@test.com"
    assert "id" in data


def test_tasks_list():
    r = client.get("/tasks")
    assert r.status_code == 200
    assert "tasks" in r.json()


def test_tasks_create_and_get():
    r = client.post(
        "/tasks",
        json={
            "title": "Integration test task",
            "dueDate": "2026-03-01",
            "assigneeId": "u_aya",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["title"] == "Integration test task"
    assert data["dueDate"] == "2026-03-01"
    assert data["assigneeId"] == "u_aya"
    tid = data["id"]

    r2 = client.get(f"/tasks/{tid}")
    assert r2.status_code == 200
    assert r2.json()["id"] == tid


def test_tasks_create_infers_due_date_and_calendar_event():
    expected_friday = _next_weekday_iso(4)
    r = client.post("/tasks", json={"title": "Submit report until Friday", "assigneeId": "u_aya"})
    assert r.status_code == 200
    task = r.json()
    assert task["dueDate"] == expected_friday

    events = client.get("/events").json()["events"]
    linked = [e for e in events if e.get("taskId") == task["id"] and e.get("type") == "task"]
    assert len(linked) >= 1


def test_tasks_patch():
    r = client.post("/tasks", json={"title": "Patch me"})
    assert r.status_code == 200
    tid = r.json()["id"]
    r2 = client.patch(f"/tasks/{tid}", json={"status": "In progress", "progress": 50})
    assert r2.status_code == 200
    assert r2.json()["status"] == "In progress"
    assert r2.json()["progress"] == 50


def test_tasks_delete():
    r = client.post("/tasks", json={"title": "To delete"})
    tid = r.json()["id"]
    r2 = client.delete(f"/tasks/{tid}")
    assert r2.status_code == 200
    r3 = client.get(f"/tasks/{tid}")
    assert r3.status_code == 404


def test_events_list():
    r = client.get("/events")
    assert r.status_code == 200
    assert "events" in r.json()


def test_events_create():
    r = client.post(
        "/events",
        json={
            "type": "event",
            "title": "Test event",
            "startAt": "2026-02-25T10:00:00Z",
            "endAt": "2026-02-25T10:30:00Z",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["title"] == "Test event"
    assert data["type"] == "event"


def test_ingest_text_invalid_without_ollama():
    """Without Ollama, ingest may return 422 or 200 with empty lists."""
    r = client.post("/ingest/text", json={"text": "Meet on Friday."})
    # If Ollama fails we return 422; if we want to allow offline we could return 200 with empty
    assert r.status_code in (200, 422)
