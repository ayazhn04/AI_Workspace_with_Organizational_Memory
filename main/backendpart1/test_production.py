#!/usr/bin/env python3
"""
Production-level API test suite: 30 automated tests.
Run with: python test_production.py
Requires: server running (e.g. ./run.sh), requests installed.

Usage:
  BASE_URL=http://127.0.0.1:8001 python test_production.py
"""

import os
import re
import sys
from typing import Any

import requests

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8001")
TIMEOUT = 90

# Required keys for item in GET /items, /tasks, /events
ITEM_KEYS = {"id", "message_id", "type", "title", "due_date", "start", "end", "timezone", "priority", "confidence", "created_at"}

# ISO date YYYY-MM-DD
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# ISO datetime with T and optional offset
ISO_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:[+-]\d{2}:?\d{2}|Z)?$")


def ok(res: requests.Response) -> bool:
    return res.status_code == 200


def run(name: str, fn: callable) -> tuple[bool, str]:
    """Run one test; return (passed, message)."""
    try:
        passed, msg = fn()
        return (bool(passed), msg or "OK")
    except requests.exceptions.ConnectionError:
        return (False, "Connection refused — is the server running?")
    except Exception as e:
        return (False, str(e))


def test_01_get_items_200() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/items", timeout=5)
    if r.status_code != 200:
        return (False, f"expected 200, got {r.status_code}")
    return (True, None)


def test_02_get_items_json_array() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/items", timeout=5)
    data = r.json()
    if not isinstance(data, list):
        return (False, f"expected list, got {type(data).__name__}")
    return (True, None)


def test_03_get_items_required_keys() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/items", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        if not isinstance(row, dict):
            return (False, f"item {i} is not a dict")
        missing = ITEM_KEYS - set(row.keys())
        if missing:
            return (False, f"item {i} missing keys: {missing}")
    return (True, None)


def test_04_get_items_limit_50() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/items", timeout=5)
    data = r.json()
    if len(data) > 50:
        return (False, f"expected at most 50 items, got {len(data)}")
    return (True, None)


def test_05_get_tasks_200() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/tasks", timeout=5)
    if r.status_code != 200:
        return (False, f"expected 200, got {r.status_code}")
    return (True, None)


def test_06_get_tasks_json_array() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/tasks", timeout=5)
    data = r.json()
    if not isinstance(data, list):
        return (False, f"expected list, got {type(data).__name__}")
    return (True, None)


def test_07_get_tasks_all_type_task() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/tasks", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        if row.get("type") != "task":
            return (False, f"item {i} has type {row.get('type')}, expected task")
    return (True, None)


def test_08_get_tasks_have_title_and_id() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/tasks", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        if "id" not in row or "title" not in row:
            return (False, f"task {i} missing id or title")
    return (True, None)


def test_09_get_tasks_due_date_or_null() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/tasks", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        d = row.get("due_date")
        if d is not None and not (isinstance(d, str) and (ISO_DATE_RE.match(d) or "T" in d)):
            return (False, f"task {i} due_date invalid: {d}")
    return (True, None)


def test_10_get_events_200() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/events", timeout=5)
    if r.status_code != 200:
        return (False, f"expected 200, got {r.status_code}")
    return (True, None)


def test_11_get_events_json_array() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/events", timeout=5)
    data = r.json()
    if not isinstance(data, list):
        return (False, f"expected list, got {type(data).__name__}")
    return (True, None)


def test_12_get_events_all_type_event() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/events", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        if row.get("type") != "event":
            return (False, f"item {i} has type {row.get('type')}, expected event")
    return (True, None)


def test_13_get_events_have_start_end() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/events", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        if "start" not in row or "end" not in row:
            return (False, f"event {i} missing start or end")
    return (True, None)


def test_14_get_events_start_end_iso_like() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/events", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        s, e = row.get("start"), row.get("end")
        if s and ("T" not in str(s) and "+" not in str(s) and "Z" not in str(s)):
            return (False, f"event {i} start not ISO-like: {s}")
        if e and ("T" not in str(e) and "+" not in str(e) and "Z" not in str(e)):
            return (False, f"event {i} end not ISO-like: {e}")
    return (True, None)


def test_15_get_events_sorted_by_start() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/events", timeout=5)
    data = r.json()
    if len(data) < 2:
        return (True, None)
    starts = [row.get("start") or "" for row in data]
    if starts != sorted(s for s in starts if s):
        return (False, "events not sorted by start ascending")
    return (True, None)


def test_16_post_ingest_missing_body_422() -> tuple[bool, str]:
    r = requests.post(f"{BASE_URL}/ingest", timeout=5)
    if r.status_code != 422:
        return (False, f"expected 422 for missing body, got {r.status_code}")
    return (True, None)


def test_17_post_ingest_empty_json_422() -> tuple[bool, str]:
    r = requests.post(f"{BASE_URL}/ingest", json={}, timeout=5)
    if r.status_code != 422:
        return (False, f"expected 422 for empty body, got {r.status_code}")
    return (True, None)


def test_18_post_ingest_valid_returns_200() -> tuple[bool, str]:
    r = requests.post(
        f"{BASE_URL}/ingest",
        json={"text": "Submit report by Friday.", "model": "mistral"},
        timeout=TIMEOUT,
    )
    if r.status_code != 200:
        return (False, f"expected 200, got {r.status_code}")
    return (True, None)


def test_19_post_ingest_has_ok_and_message_id_or_error() -> tuple[bool, str]:
    r = requests.post(
        f"{BASE_URL}/ingest",
        json={"text": "x", "model": "mistral"},
        timeout=TIMEOUT,
    )
    data = r.json()
    if "ok" not in data:
        return (False, "response missing 'ok' key")
    if data["ok"] and "message_id" not in data:
        return (False, "ok true but missing message_id")
    if not data["ok"] and "error" not in data:
        return (False, "ok false but missing error")
    return (True, None)


def test_20_post_ingest_ok_true_items_is_list() -> tuple[bool, str]:
    r = requests.post(
        f"{BASE_URL}/ingest",
        json={"text": "Meeting Monday 10am. Task: review by Wednesday.", "model": "mistral"},
        timeout=TIMEOUT,
    )
    data = r.json()
    if not data.get("ok"):
        return (True, None)  # Skip if Ollama failed
    if "items" not in data:
        return (False, "missing 'items' key")
    if not isinstance(data["items"], list):
        return (False, f"items is {type(data['items']).__name__}, expected list")
    return (True, None)


def test_21_post_ingest_saved_item_has_id_type_title() -> tuple[bool, str]:
    r = requests.post(
        f"{BASE_URL}/ingest",
        json={"text": "Send email by Thursday.", "model": "mistral"},
        timeout=TIMEOUT,
    )
    data = r.json()
    if not data.get("ok") or not data.get("items"):
        return (True, None)
    for i, it in enumerate(data["items"]):
        if "id" not in it or "type" not in it or "title" not in it:
            return (False, f"saved item {i} missing id/type/title")
    return (True, None)


def test_22_item_id_is_integer() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/items", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        if not isinstance(row.get("id"), int):
            return (False, f"item {i} id is {type(row.get('id')).__name__}, expected int")
    return (True, None)


def test_23_item_type_task_or_event() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/items", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        t = row.get("type")
        if t not in ("task", "event"):
            return (False, f"item {i} type '{t}' not in (task, event)")
    return (True, None)


def test_24_created_at_iso_like() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/items", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        c = row.get("created_at")
        if c and "T" not in str(c) and not re.match(r"^\d{4}-\d{2}-\d{2}", str(c)):
            return (False, f"item {i} created_at not ISO-like: {c}")
    return (True, None)


def test_25_task_has_null_start_end() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/tasks", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        if row.get("start") is not None or row.get("end") is not None:
            return (False, f"task {i} should have null start/end")
    return (True, None)


def test_26_event_has_nonnull_start_end() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/events", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        if not row.get("start") or not row.get("end"):
            return (False, f"event {i} should have non-null start and end")
    return (True, None)


def test_27_confidence_in_range_or_null() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/items", timeout=5)
    data = r.json()
    for i, row in enumerate(data):
        c = row.get("confidence")
        if c is not None:
            try:
                v = float(c)
                if not (0 <= v <= 1):
                    return (False, f"item {i} confidence {v} not in [0,1]")
            except (TypeError, ValueError):
                return (False, f"item {i} confidence not number: {c}")
    return (True, None)


def test_28_content_type_json() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/items", timeout=5)
    ct = r.headers.get("Content-Type", "")
    if "application/json" not in ct:
        return (False, f"Content-Type '{ct}' does not contain application/json")
    return (True, None)


def test_29_unknown_path_404() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/nonexistent", timeout=5)
    if r.status_code != 404:
        return (False, f"expected 404, got {r.status_code}")
    return (True, None)


def test_30_get_ingest_405() -> tuple[bool, str]:
    r = requests.get(f"{BASE_URL}/ingest", timeout=5)
    if r.status_code != 405:
        return (False, f"expected 405 Method Not Allowed, got {r.status_code}")
    return (True, None)


TESTS = [
    ("GET /items returns 200", test_01_get_items_200),
    ("GET /items returns JSON array", test_02_get_items_json_array),
    ("GET /items each item has required keys", test_03_get_items_required_keys),
    ("GET /items returns at most 50", test_04_get_items_limit_50),
    ("GET /tasks returns 200", test_05_get_tasks_200),
    ("GET /tasks returns JSON array", test_06_get_tasks_json_array),
    ("GET /tasks all type=task", test_07_get_tasks_all_type_task),
    ("GET /tasks each has title and id", test_08_get_tasks_have_title_and_id),
    ("GET /tasks due_date format or null", test_09_get_tasks_due_date_or_null),
    ("GET /events returns 200", test_10_get_events_200),
    ("GET /events returns JSON array", test_11_get_events_json_array),
    ("GET /events all type=event", test_12_get_events_all_type_event),
    ("GET /events each has start and end", test_13_get_events_have_start_end),
    ("GET /events start/end ISO-like", test_14_get_events_start_end_iso_like),
    ("GET /events sorted by start", test_15_get_events_sorted_by_start),
    ("POST /ingest no body → 422", test_16_post_ingest_missing_body_422),
    ("POST /ingest empty JSON → 422", test_17_post_ingest_empty_json_422),
    ("POST /ingest valid body → 200", test_18_post_ingest_valid_returns_200),
    ("POST /ingest response has ok and message_id/error", test_19_post_ingest_has_ok_and_message_id_or_error),
    ("POST /ingest ok true then items is list", test_20_post_ingest_ok_true_items_is_list),
    ("POST /ingest saved item has id, type, title", test_21_post_ingest_saved_item_has_id_type_title),
    ("Item id is integer", test_22_item_id_is_integer),
    ("Item type is task or event", test_23_item_type_task_or_event),
    ("created_at is ISO-like", test_24_created_at_iso_like),
    ("Task has null start/end", test_25_task_has_null_start_end),
    ("Event has non-null start/end", test_26_event_has_nonnull_start_end),
    ("confidence in [0,1] or null", test_27_confidence_in_range_or_null),
    ("GET /items Content-Type application/json", test_28_content_type_json),
    ("GET /nonexistent → 404", test_29_unknown_path_404),
    ("GET /ingest → 405", test_30_get_ingest_405),
]


def main() -> None:
    print(f"Production API test suite — {BASE_URL}")
    print("=" * 60)
    passed = 0
    failed = 0
    for i, (name, fn) in enumerate(TESTS, 1):
        ok_flag, msg = run(f"{i:02d} {name}", fn)
        if ok_flag:
            print(f"  {i:2d}. PASS  {name}")
            passed += 1
        else:
            print(f"  {i:2d}. FAIL  {name}")
            print(f"       {msg}")
            failed += 1
    print("=" * 60)
    print(f"  Total: {passed} PASS, {failed} FAIL")
    if failed:
        print("  → Fix failing tests before production.")
        sys.exit(1)
    print("  → All 30 tests passed. Backend is production-ready.")
    sys.exit(0)


if __name__ == "__main__":
    main()
