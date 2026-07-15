"""Ollama integration: extract tasks and events from text via local LLM."""
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from config import settings


EXTRACT_SYSTEM = """You extract tasks and calendar events from text. Reply with ONLY a single JSON object, no other text.
Use this exact shape (all fields required unless noted):
{
  "tasks": [
    {
      "title": "string",
      "description": "string or empty",
      "due_date": "YYYY-MM-DD or null",
      "priority": "low|medium|high or null",
      "assignee": "person name or null"
    }
  ],
  "events": [
    {
      "title": "string",
      "start": "ISO datetime or date YYYY-MM-DD",
      "end": "ISO datetime or null",
      "attendees": "comma-separated names or empty string"
    }
  ]
}
Today's date for relative refs (e.g. "Friday") is {ref_date}.
Return only valid JSON."""


def _call_ollama(prompt: str, system: str) -> Optional[str]:
    url = f"{settings.ollama_base_url.rstrip('/')}/api/generate"
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "system": system,
        "stream": False,
    }
    try:
        with httpx.Client(timeout=60.0) as client:
            r = client.post(url, json=payload)
            r.raise_for_status()
            data = r.json()
            return data.get("response")
    except Exception as e:
        print(f"Ollama request failed: {e}")
        return None


def _repair_json(raw: str) -> Optional[Dict]:
    """Try to extract and parse JSON from model output."""
    raw = raw.strip()
    # Strip markdown code block if present
    if raw.startswith("```"):
        raw = re.sub(r"^```\w*\n?", "", raw)
        raw = re.sub(r"\n?```\s*$", "", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # Try to find {...}
    m = re.search(r"\{[\s\S]*\}", raw)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass
    return None


def extract_from_text(text: str, ref_date: Optional[datetime] = None) -> Dict[str, Any]:
    """Call Ollama and return parsed { tasks: [...], events: [...] } with optional raw output."""
    ref_date = ref_date or datetime.now(timezone.utc)
    ref_str = ref_date.strftime("%Y-%m-%d")
    system = EXTRACT_SYSTEM.format(ref_date=ref_str)
    prompt = f"Extract all tasks and calendar events from this text:\n\n{text[:8000]}"
    response = _call_ollama(prompt, system)
    if not response:
        return {"tasks": [], "events": [], "raw_model_output": None, "error": "Ollama request failed"}

    parsed = _repair_json(response)
    if not parsed:
        return {"tasks": [], "events": [], "raw_model_output": response, "error": "Invalid JSON"}

    tasks = parsed.get("tasks") or []
    events = parsed.get("events") or []
    if not isinstance(tasks, list):
        tasks = []
    if not isinstance(events, list):
        events = []

    return {
        "tasks": tasks,
        "events": events,
        "raw_model_output": parsed,
    }
