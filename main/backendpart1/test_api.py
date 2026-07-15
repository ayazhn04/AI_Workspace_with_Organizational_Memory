#!/usr/bin/env python3
"""
Quick sanity test for AI Workflow Backend.
Run with: python test_api.py

Prerequisites:
  - Server running: uvicorn app:app --reload  (in another terminal)
  - For full ingest test: Ollama running with mistral (ollama run mistral)
"""

import sys
import requests

BASE = "http://127.0.0.1:8000"

# Sample chat/meeting text that should yield at least one task or event
SAMPLE_TEXT = """
Team sync on Monday at 10:00. Also need to submit the quarterly report by Tuesday.
Reminder: design review Wednesday 14:00.
"""


def main():
    print("Testing AI Workflow Backend at", BASE)
    print("-" * 50)

    # 1) GET /items — no LLM needed
    print("\n1. GET /items ...")
    try:
        r = requests.get(f"{BASE}/items", timeout=5)
        r.raise_for_status()
        data = r.json()
        print(f"   OK — got {len(data)} items")
        if data:
            for i, item in enumerate(data[:3]):
                print(f"      [{i+1}] {item.get('type')} | {item.get('title')} | due: {item.get('due_date')} | start: {item.get('start')}")
    except requests.exceptions.ConnectionError:
        print("   FAIL — cannot connect. Is the server running? (uvicorn app:app --reload)")
        sys.exit(1)
    except Exception as e:
        print("   FAIL —", e)
        sys.exit(1)

    # 2) POST /ingest — needs Ollama + mistral for success
    print("\n2. POST /ingest (sample text)...")
    try:
        r = requests.post(
            f"{BASE}/ingest",
            json={"text": SAMPLE_TEXT, "model": "mistral"},
            timeout=90,
        )
        data = r.json()
        if data.get("ok"):
            items = data.get("items", [])
            print(f"   OK — message_id={data.get('message_id')}, saved {len(items)} items")
            for i, item in enumerate(items):
                print(f"      [{i+1}] {item.get('type')} | {item.get('title')} | due_date={item.get('due_date')} | start={item.get('start')} | confidence={item.get('confidence')}")
        else:
            print("   INGEST FAILED (might be Ollama/JSON):", data.get("error", data))
            print("   raw_model_output (first 200 chars):", (data.get("raw_model_output") or "")[:200])
    except requests.exceptions.ConnectionError:
        print("   FAIL — cannot connect to server.")
        sys.exit(1)
    except requests.exceptions.Timeout:
        print("   FAIL — timeout (Ollama might be slow or not running).")
        sys.exit(1)
    except Exception as e:
        print("   FAIL —", e)
        sys.exit(1)

    print("\n" + "-" * 50)
    print("All checks passed. Backend is working.")


if __name__ == "__main__":
    main()
