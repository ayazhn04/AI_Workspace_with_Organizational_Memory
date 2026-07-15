"""
AI Workflow Backend — production-ready FastAPI service.
Ingests chat/meeting text, extracts tasks and events via Ollama LLM,
normalizes dates (Asia/Qyzylorda), and persists to SQLite.
"""

import re
import json
import sqlite3
import os
import logging
from uuid import uuid4
from datetime import datetime, timezone, date, time, timedelta
from zoneinfo import ZoneInfo
from typing import Any

import requests
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from meeting_summary_ai_new import (
    configure_meeting_summary_context,
    ensure_meeting_tables,
    router as meetings_router,
)

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
DB_PATH = "tasks.db"
LOCAL_TZ = ZoneInfo("Asia/Qyzylorda")
TEAM_MEMBERS = {
    "aya": "Aya",
    "ayazhan": "Ayazhan",
    "zhansulu": "Zhansulu",
    "aigerim": "Aigerim",
}
logger = logging.getLogger("uvicorn.error")
SERVER_BOOT_ID = str(uuid4())
SERVER_STARTED_AT = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

app = FastAPI(title="AI Workflow Backend")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(meetings_router)


class WSManager:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


ws_manager = WSManager()
pending_ai_suggestions: dict[int, dict[str, list[dict[str, Any]]]] = {}


# -----------------------------------------------------------------------------
# Request/Response models
# -----------------------------------------------------------------------------
class IngestRequest(BaseModel):
    text: str
    model: str = "mistral"


class ChatSendRequest(BaseModel):
    sender: str
    text: str
    auto_confirm: bool = True


class TaskConfirmRequest(BaseModel):
    message_id: int
    tasks: list[dict[str, Any]]


class EventConfirmRequest(BaseModel):
    message_id: int
    events: list[dict[str, Any]]


# -----------------------------------------------------------------------------
# Database
# -----------------------------------------------------------------------------
def init_db() -> None:
    """Create SQLite tables if they do not exist."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT,
            text TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            title TEXT NOT NULL,
            due_date TEXT,
            start TEXT,
            end TEXT,
            timezone TEXT,
            priority TEXT,
            assignee_name TEXT,
            confidence REAL NOT NULL,
            raw_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(message_id) REFERENCES messages(id)
        )
    """)
    cur.execute("PRAGMA table_info(items)")
    existing_columns = {row[1] for row in cur.fetchall()}
    if "assignee_name" not in existing_columns:
        cur.execute("ALTER TABLE items ADD COLUMN assignee_name TEXT")
    cur.execute("PRAGMA table_info(messages)")
    msg_columns = {row[1] for row in cur.fetchall()}
    if "sender" not in msg_columns:
        cur.execute("ALTER TABLE messages ADD COLUMN sender TEXT")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            due_at TEXT,
            priority TEXT,
            status TEXT NOT NULL DEFAULT 'Not started',
            assignee TEXT,
            message_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY(message_id) REFERENCES messages(id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            start_at TEXT NOT NULL,
            end_at TEXT NOT NULL,
            attendees TEXT,
            message_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY(message_id) REFERENCES messages(id)
        )
    """)
    ensure_meeting_tables(cur)
    conn.commit()
    conn.close()


# -----------------------------------------------------------------------------
# LLM integration
# -----------------------------------------------------------------------------
def extract_first_json_object(s: str) -> str:
    """Extract the first {...} substring that forms valid JSON. Raises ValueError if none found."""
    s = (s or "").strip()
    first = s.find("{")
    last = s.rfind("}")
    if first == -1 or last == -1 or last <= first:
        raise ValueError("No JSON object found in model output.")
    return s[first : last + 1]


def call_ollama(model: str, prompt: str) -> str:
    """POST to Ollama /api/generate; returns response text. Raises on HTTP/connection errors."""
    payload = {"model": model, "prompt": prompt, "stream": False}
    r = requests.post(OLLAMA_URL, json=payload, timeout=120)
    r.raise_for_status()
    data = r.json()
    return (data.get("response") or "").strip()


def build_prompt(text: str) -> str:
    """Build extraction prompt for the LLM (tasks + events, weekday/time fields, no calendar math)."""
    template = """You are an AI project assistant that analyzes BOTH casual chat messages and formal meeting reports.
Your job is to DETECT real tasks and calendar events, not to blindly output structure.

STRICT OUTPUT:
- Output ONLY valid minified JSON.
- No markdown. No code fences. No explanations.
- Top-level format MUST be: {"items":[...]}.

IMPORTANT CONSTRAINTS:
- Local timezone: Asia/Qyzylorda
- DO NOT do calendar math (do NOT convert weekday -> actual date).
- Keep ISO dates only if explicitly written as YYYY-MM-DD.
- If user says a weekday (Mon..Sun), keep it as a weekday string field.
- Extract time if explicitly mentioned; otherwise leave time null.

DETECTION GOALS (HIGH PRECISION):
Only create an item when there is a clear intention/commitment or an explicit plan.
Avoid extracting: opinions with no action, vague wishes, past-only events, jokes/hypotheticals, duplicates.
If a person name is present (e.g., "Aigerim", "Zhansulu", "John"), put it into assignee.

PRIORITY INFERENCE:
critical/high/medium/low (default medium).

ALLOWED ITEM SCHEMAS ONLY:
Task: {"type":"task","title":string,"assignee":string|null,"due_day":string|null,"due_date":string|null,"priority":"low|medium|high|critical","evidence":string}
Event: {"type":"event","title":string,"assignee":string|null,"day":string|null,"start_date":string|null,"start_time":string|null,"end_time":string|null,"timezone":"Asia/Qyzylorda","evidence":string}

EVIDENCE:
For every item, include evidence max 12 words copied from text.

Now analyze this text:
<<<
{TEXT}
>>>"""
    return template.replace("{TEXT}", text)


def build_chat_extract_system() -> str:
    return (
        "Extract tasks and events from collaboration chat. "
        "Only include actionable work commitments/requests. "
        "Create a task only when there is a concrete work action (deliverable/meeting/follow-up) "
        "and either an explicit assignee/owner or clear imperative request. "
        "Do not extract casual chat, personal wishes, jokes, poetry, greetings, or vague intent. "
        "Examples non-actionable: 'I want coffee', 'roses are red', 'I am tired', 'nice weather'. "
        "If text is not clearly work-related action, output no tasks/events. "
        "For non-actionable input return empty arrays. "
        "Return ONLY strict JSON with keys tasks/events. No markdown."
    )


def build_chat_extract_user(text: str) -> str:
    return f"""Extract actionable tasks/events from this text:
<<<
{text}
>>>

Rules:
- Extract only actionable WORK items.
- Required for task extraction:
  1) concrete work verb and object (e.g., finish report, prepare slides, submit repo), and
  2) clear owner/assignee or direct request context.
- Do NOT create tasks for personal desires or chit-chat:
  "I want coffee", "I want to sleep", "roses are red", "hello", "thanks".
- If message is ambiguous or non-work, return empty arrays.
- Prefer precision over recall: when unsure, output empty arrays.
- If no actionable tasks/events, return {{"tasks":[],"events":[]}}.

Output strict JSON:
{{
  "tasks": [
    {{
      "title": "string",
      "assignees": ["Zhansulu"],
      "due_day": "Friday or null",
      "due_date": "YYYY-MM-DD or null",
      "due_time": "HH:MM or null",
      "priority": "low|medium|high|critical",
      "confidence": 0.0,
      "evidence": "short quote"
    }}
  ],
  "events": [
    {{
      "title": "string",
      "start_day": "Friday or null",
      "start_time": "HH:MM or null",
      "end_time": "HH:MM or null",
      "attendees": ["Aya"],
      "confidence": 0.0
    }}
  ]
}}"""


def call_ollama_chat_extract(text: str, model: str | None = None) -> dict[str, Any]:
    payload = {
        "model": model or OLLAMA_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": build_chat_extract_system()},
            {"role": "user", "content": build_chat_extract_user(text)},
        ],
    }
    r = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=120)
    r.raise_for_status()
    data = r.json()
    content = ((data.get("message") or {}).get("content") or "").strip()
    json_str = extract_first_json_object(content)
    parsed = json.loads(json_str)
    if not isinstance(parsed, dict):
        return {"tasks": [], "events": []}
    tasks = parsed.get("tasks") if isinstance(parsed.get("tasks"), list) else []
    events = parsed.get("events") if isinstance(parsed.get("events"), list) else []
    return {"tasks": tasks, "events": events}


# -----------------------------------------------------------------------------
# Weekday and date helpers
# -----------------------------------------------------------------------------
WEEKDAY_MAP = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}


def next_occurrence_of_weekday(today: date, weekday_name: str) -> date | None:
    """Return the next occurrence of the given weekday after today (Asia/Qyzylorda semantics)."""
    if not weekday_name:
        return None
    key = weekday_name.strip().lower()
    if key not in WEEKDAY_MAP:
        return None
    target = WEEKDAY_MAP[key]
    delta = (target - today.weekday()) % 7
    if delta == 0:
        delta = 7
    return today + timedelta(days=delta)


def parse_iso_date(d: str) -> date | None:
    """Parse YYYY-MM-DD; return None on invalid."""
    if not d or not isinstance(d, str):
        return None
    try:
        return date.fromisoformat(d.strip()[:10])
    except Exception:
        return None


def iso_dt_local(d: date, hour: int, minute: int) -> str:
    """Build ISO datetime string in Asia/Qyzylorda for given date and time."""
    dt = datetime.combine(d, time(hour, minute), tzinfo=LOCAL_TZ)
    return dt.isoformat()


def _to_utc_iso(dt: datetime) -> str:
    """Return ISO 8601 in UTC with Z suffix."""
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_datetime_any(value: str | None) -> datetime | None:
    """Parse datetime/date text and attach timezone if missing (assume Asia/Qyzylorda)."""
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            d = date.fromisoformat(text)
            return datetime.combine(d, time(9, 0), tzinfo=LOCAL_TZ)
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=LOCAL_TZ)
        return dt
    except Exception:
        return None


def normalize_event_window_to_utc(
    start: str | None, end: str | None, default_minutes: int = 60
) -> tuple[str | None, str | None]:
    """Normalize start/end to UTC ISO strings and ensure end exists."""
    start_dt = parse_datetime_any(start)
    if start_dt is None:
        return None, None
    end_dt = parse_datetime_any(end)
    if end_dt is None or end_dt <= start_dt:
        end_dt = start_dt + timedelta(minutes=default_minutes)
    return _to_utc_iso(start_dt), _to_utc_iso(end_dt)


def parse_weekday_name(name: str | None) -> date | None:
    if not name:
        return None
    return next_occurrence_of_weekday(datetime.now().date(), name)


def parse_name_tokens(text: str) -> list[str]:
    found: list[str] = []
    for m in re.findall(r"@([A-Za-z]+)", text or "", flags=re.I):
        key = m.strip().lower()
        if key in TEAM_MEMBERS and TEAM_MEMBERS[key] not in found:
            found.append(TEAM_MEMBERS[key])
    return found


def parse_member_names(text: str) -> list[str]:
    found: list[str] = []
    src = text or ""
    for key, display in TEAM_MEMBERS.items():
        if re.search(rf"\b@?{re.escape(key)}\b", src, flags=re.I) and display not in found:
            found.append(display)
    return found


def has_team_marker(text: str) -> bool:
    return bool(re.search(r"\b(team|everyone|all)\b", text or "", flags=re.I))


def extract_weekday_token(text: str | None) -> str | None:
    if not text:
        return None
    m = re.search(
        r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)\b",
        text,
        flags=re.I,
    )
    return m.group(1) if m else None


def extract_relative_day_token(text: str | None) -> str | None:
    if not text:
        return None
    if re.search(r"\btoday\b", text, flags=re.I):
        return "today"
    if re.search(r"\btomorrow\b", text, flags=re.I):
        return "tomorrow"
    return None


def extract_time_token(text: str | None) -> str | None:
    if not text:
        return None
    m = re.search(r"\b(\d{1,2}:\d{2})\b", text)
    if m:
        return m.group(1)
    m = re.search(r"\b(\d{1,2}\s*(?:am|pm))\b", text, flags=re.I)
    if m:
        return m.group(1)
    return None


def extract_explicit_date_token(text: str | None) -> date | None:
    if not text:
        return None
    now_local = datetime.now().date()
    src = text.strip()

    iso = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", src)
    if iso:
        try:
            year = int(iso.group(1))
            # Guardrail against model hallucinating stale years (e.g. 2022).
            # Accept only near-current years in chat parsing.
            if year < now_local.year or year > now_local.year + 1:
                return None
            return date(year, int(iso.group(2)), int(iso.group(3)))
        except ValueError:
            return None

    m = re.search(r"\b(\d{1,2})[./](\d{1,2})\b", src)
    if not m:
        return None
    day_num = int(m.group(1))
    month_num = int(m.group(2))
    try:
        candidate = date(now_local.year, month_num, day_num)
    except ValueError:
        return None
    if candidate < now_local:
        try:
            candidate = date(now_local.year + 1, month_num, day_num)
        except ValueError:
            return None
    return candidate


def resolve_deadline(text: str) -> str | None:
    """Resolve deadline from free text and return local ISO datetime without timezone."""
    src = (text or "").strip().lower()
    if not src:
        return None

    target_date = extract_explicit_date_token(src)
    if not target_date:
        relative = extract_relative_day_token(src)
        today_local = datetime.now().date()
        if relative == "today":
            target_date = today_local
        elif relative == "tomorrow":
            target_date = today_local + timedelta(days=1)

    if not target_date:
        weekday = extract_weekday_token(src)
        if weekday:
            target_date = parse_weekday_name(weekday)

    if not target_date:
        return None

    hour, minute = 23, 59
    token = extract_time_token(src)
    if token:
        hm = parse_hhmm(token)
        if hm:
            hour, minute = hm

    return datetime.combine(target_date, time(hour, minute, 0)).isoformat(timespec="seconds")


def normalize_task_assignees(raw: dict[str, Any], full_text: str) -> list[str]:
    model_assignees = [str(a).strip().replace("@", "") for a in (raw.get("assignees") or []) if str(a).strip()]
    model_names = [a for a in model_assignees if a.lower() in TEAM_MEMBERS]
    model_names = [TEAM_MEMBERS[a.lower()] for a in model_names]

    local_text = " ".join(
        [
            str(raw.get("evidence") or ""),
            str(raw.get("title") or ""),
        ]
    ).strip()

    # Per-task assignment first (do not spread global @mentions to every task).
    local_mentions = parse_name_tokens(local_text)
    local_names = parse_member_names(local_text)
    if has_team_marker(local_text):
        return ["Team"]
    if local_mentions:
        return local_mentions
    if local_names:
        return local_names
    if model_names:
        return model_names

    # Fallbacks for underspecified model output.
    if has_team_marker(full_text):
        return ["Team"]
    global_mentions = parse_name_tokens(full_text)
    if len(global_mentions) == 1:
        return global_mentions
    return ["Team"]


ACTION_VERBS = re.compile(
    r"\b(finish|prepare|submit|send|review|complete|build|create|update|fix|write|plan|schedule|deliver)\b",
    flags=re.I,
)

def _clean_task_segment_title(segment: str) -> str:
    s = segment or ""
    s = re.sub(r"@([A-Za-z]+)", " ", s)
    for key in TEAM_MEMBERS:
        s = re.sub(rf"\b{re.escape(key)}\b", " ", s, flags=re.I)
    s = re.sub(r"\b(team|everyone|all)\b", " ", s, flags=re.I)
    s = re.sub(r"\bby\b\s+\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)\b", " ", s, flags=re.I)
    s = clean_title(s)
    return s


def fallback_extract_tasks_from_text(message_id: int, text: str) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for raw_segment in re.split(r"[.;\n]+", text or ""):
        segment = raw_segment.strip()
        if not segment:
            continue
        local_assignees: list[str] = []
        if has_team_marker(segment):
            local_assignees = ["Team"]
        else:
            local_assignees = parse_name_tokens(segment) or parse_member_names(segment)
        if not local_assignees:
            continue
        weekday = extract_weekday_token(segment)
        explicit_date = extract_explicit_date_token(segment)
        explicit_time = extract_time_token(segment)
        has_action = bool(ACTION_VERBS.search(segment))
        if not weekday and not explicit_date and not explicit_time and not has_action:
            continue
        title = _clean_task_segment_title(segment)
        if not title or title == "Untitled":
            continue
        due_at = resolve_deadline(segment)
        for assignee in local_assignees:
            tasks.append({
                "title": title[0].upper() + title[1:] if title else title,
                "assignee": assignee,
                "priority": "medium",
                "confidence": 0.6,
                "evidence": segment[:160],
                "due_at": due_at,
                "message_id": message_id,
            })
    return tasks


def resolve_task_due_at(raw: dict[str, Any]) -> str | None:
    deadline_text = str(raw.get("deadline_text") or "").strip()
    if deadline_text:
        return resolve_deadline(deadline_text)

    parts = [
        str(raw.get("due_date") or "").strip(),
        str(raw.get("due_day") or "").strip(),
        str(raw.get("due_relative") or "").strip(),
        str(raw.get("due_time") or "").strip(),
    ]
    composed = " ".join([p for p in parts if p]).strip()
    if not composed:
        return None
    return resolve_deadline(composed)


def resolve_event_window(raw: dict[str, Any]) -> tuple[str | None, str | None]:
    start_day = raw.get("start_day")
    start_time = raw.get("start_time")
    end_time = raw.get("end_time")

    event_date = parse_weekday_name(start_day) if isinstance(start_day, str) else None
    if not event_date:
        return None, None

    sh, sm = (parse_hhmm(start_time) if isinstance(start_time, str) else None) or (9, 0)
    start_local = datetime.combine(event_date, time(sh, sm), tzinfo=LOCAL_TZ)
    start_iso = _to_utc_iso(start_local)

    if isinstance(end_time, str) and parse_hhmm(end_time):
        eh, em = parse_hhmm(end_time) or (sh + 1, sm)
        end_local = datetime.combine(event_date, time(eh, em), tzinfo=LOCAL_TZ)
    else:
        end_local = start_local + timedelta(minutes=60)
    end_iso = _to_utc_iso(end_local if end_local > start_local else start_local + timedelta(minutes=60))
    return start_iso, end_iso


def normalize_ai_suggestions_for_message(message_id: int, text: str, extracted: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    mentions = parse_name_tokens(text)
    tasks_out: list[dict[str, Any]] = []
    events_out: list[dict[str, Any]] = []

    for t in extracted.get("tasks") or []:
        if not isinstance(t, dict) or not str(t.get("title") or "").strip():
            continue
        local_time_text = " ".join(
            [
                str(t.get("evidence") or ""),
                str(t.get("title") or ""),
                str(t.get("due_date") or ""),
                str(t.get("due_day") or ""),
                str(t.get("due_time") or ""),
            ]
        ).strip()
        rel = extract_relative_day_token(local_time_text)
        if rel:
            t["due_relative"] = rel
            t["due_day"] = None
            t["due_date"] = None
        if not t.get("due_day") and not t.get("due_relative"):
            inferred_day = extract_weekday_token(local_time_text)
            if inferred_day:
                t["due_day"] = inferred_day
        if not t.get("due_time"):
            inferred_time = extract_time_token(local_time_text)
            if inferred_time:
                t["due_time"] = inferred_time
        t["deadline_text"] = local_time_text
        due_at = resolve_task_due_at(t)
        assignees = normalize_task_assignees(t, text)
        for who in assignees:
            tasks_out.append({
                "title": str(t.get("title")).strip(),
                "assignee": who.replace("@", ""),
                "priority": str(t.get("priority") or "medium").lower(),
                "confidence": float(t.get("confidence") or 0.7),
                "evidence": str(t.get("evidence") or "")[:160],
                "due_at": due_at,
                "message_id": message_id,
            })

    for e in extracted.get("events") or []:
        if not isinstance(e, dict) or not str(e.get("title") or "").strip():
            continue
        start_at, end_at = resolve_event_window(e)
        if not start_at:
            continue
        attendees = e.get("attendees") if isinstance(e.get("attendees"), list) else []
        attendees_clean = [str(a).strip().replace("@", "") for a in attendees if str(a).strip()]
        if not attendees_clean and mentions:
            attendees_clean = mentions
        events_out.append({
            "title": str(e.get("title")).strip(),
            "start_at": start_at,
            "end_at": end_at,
            "attendees": attendees_clean,
            "confidence": float(e.get("confidence") or 0.7),
            "message_id": message_id,
        })

    # Deterministic fallback for missed model tasks, especially multi-assignee messages.
    fallback_tasks = fallback_extract_tasks_from_text(message_id, text)
    seen_keys = {
        (
            str(t.get("title") or "").strip().lower(),
            str(t.get("assignee") or "").strip().lower(),
            str(t.get("due_at") or ""),
        )
        for t in tasks_out
    }
    for t in fallback_tasks:
        key = (
            str(t.get("title") or "").strip().lower(),
            str(t.get("assignee") or "").strip().lower(),
            str(t.get("due_at") or ""),
        )
        if key in seen_keys:
            continue
        seen_keys.add(key)
        tasks_out.append(t)

    return {"tasks": tasks_out, "events": events_out}


def parse_hhmm(s: str) -> tuple[int, int] | None:
    """Parse 'HH:MM' or 'H:MM'; return (hour, minute) or None."""
    if not s or not isinstance(s, str):
        return None
    s = s.strip()
    # Allow 24h and simple patterns like 3pm -> we treat as 15:00 only if we have colon
    if ":" in s:
        parts = s.split(":")
        try:
            hh = int(parts[0].strip())
            mm = int(parts[1].strip()[:2])
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                return hh, mm
        except (ValueError, IndexError):
            pass
    # Optional: "3pm" / "3 am" style
    m = re.match(r"(\d{1,2})\s*(am|pm)", s, re.I)
    if m:
        try:
            h = int(m.group(1))
            if m.group(2).lower() == "pm" and h != 12:
                h += 12
            elif m.group(2).lower() == "am" and h == 12:
                h = 0
            if 0 <= h <= 23:
                return h, 0
        except (ValueError, IndexError):
            pass
    return None


# -----------------------------------------------------------------------------
# Title cleaning
# -----------------------------------------------------------------------------
# Words to strip from titles (deadline, due, by, before, until + weekday names handled by regex)
TITLE_STOPWORDS = re.compile(
    r"\b(deadline|due|by|before|until)\b",
    re.IGNORECASE
)
# Weekday names (full and short)
WEEKDAY_PATTERN = re.compile(
    r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)\b",
    re.IGNORECASE
)
# ISO date YYYY-MM-DD
ISO_DATE_PATTERN = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# Time expressions: 15:00, 15:30, 3pm, 3:30 pm, 9am
TIME_PATTERN = re.compile(
    r"\b\d{1,2}:\d{2}(?:\s*[ap]m)?|\b\d{1,2}\s*[ap]m\b",
    re.IGNORECASE
)


def clean_title(title: str) -> str:
    """Remove weekday names, ISO dates, time expressions, and stopwords (deadline, due, by, before, until)."""
    if not title or not isinstance(title, str):
        return (title or "").strip() or "Untitled"
    t = title.strip()
    t = TITLE_STOPWORDS.sub("", t)
    t = WEEKDAY_PATTERN.sub("", t)
    t = ISO_DATE_PATTERN.sub("", t)
    t = TIME_PATTERN.sub("", t)
    # Collapse spaces and trim
    t = re.sub(r"\s+", " ", t).strip()
    return t or "Untitled"


# -----------------------------------------------------------------------------
# Normalization and deterministic confidence
# -----------------------------------------------------------------------------
def normalize_and_fill_dates(items: list[dict]) -> list[dict]:
    """
    Convert weekday words -> ISO dates (next occurrence after today in Asia/Qyzylorda).
    Build start/end for events. Apply deterministic confidence (do not trust model).
    Clean titles. Returns list of normalized item dicts.
    """
    today = datetime.now(LOCAL_TZ).date()
    normalized = []

    for it in items:
        if not isinstance(it, dict):
            continue

        it_type = (it.get("type") or "").strip().lower()
        raw_title = (it.get("title") or it.get("summary") or "").strip() or "Untitled"
        title = clean_title(raw_title)

        tz = (it.get("timezone") or "Asia/Qyzylorda").strip()
        priority = (it.get("priority") or "medium").strip().lower()
        if priority not in {"low", "medium", "high", "critical"}:
            priority = "medium"

        due_date = it.get("due_date")
        start = it.get("start")
        end = it.get("end")
        start_date = it.get("start_date")
        end_date = it.get("end_date")
        due_day = it.get("due_day") or it.get("deadline_day") or it.get("day_due")
        day = it.get("day") or it.get("event_day")
        start_time = it.get("start_time")
        end_time = it.get("end_time")
        assignee_name = (it.get("assignee") or it.get("owner") or it.get("person") or "").strip() if isinstance((it.get("assignee") or it.get("owner") or it.get("person") or ""), str) else None

        out: dict = {
            "type": it_type,
            "title": title,
            "priority": priority,
            "timezone": tz if it_type == "event" else None,
            "assignee_name": assignee_name or None,
            "due_date": None,
            "start": None,
            "end": None,
            "confidence": 0.7,
        }

        # ---- TASKS ----
        if it_type == "task":
            if isinstance(due_date, str) and parse_iso_date(due_date):
                out["due_date"] = parse_iso_date(due_date).isoformat()
            elif isinstance(start_date, str) and parse_iso_date(start_date):
                out["due_date"] = parse_iso_date(start_date).isoformat()
            elif isinstance(end_date, str) and parse_iso_date(end_date):
                out["due_date"] = parse_iso_date(end_date).isoformat()
            else:
                d = next_occurrence_of_weekday(today, str(due_day)) if due_day else None
                out["due_date"] = d.isoformat() if d else None
            # Deterministic confidence: due_date present -> 1.0, else 0.7
            out["confidence"] = 1.0 if out["due_date"] else 0.7

        # ---- EVENTS ----
        elif it_type == "event":
            out["timezone"] = tz
            if isinstance(start, str) and "T" in start and isinstance(end, str) and "T" in end:
                out["start"] = start
                out["end"] = end
                out["confidence"] = 1.0
            else:
                event_date = None
                if isinstance(start_date, str) and parse_iso_date(start_date):
                    event_date = parse_iso_date(start_date)
                elif isinstance(end_date, str) and parse_iso_date(end_date):
                    event_date = parse_iso_date(end_date)
                else:
                    event_date = next_occurrence_of_weekday(today, str(day)) if day else None

                st = parse_hhmm(start_time) if isinstance(start_time, str) else None
                et = parse_hhmm(end_time) if isinstance(end_time, str) else None

                if event_date is None:
                    out["start"] = None
                    out["end"] = None
                    out["confidence"] = 0.7
                else:
                    if st is not None and et is not None:
                        out["start"] = iso_dt_local(event_date, st[0], st[1])
                        out["end"] = iso_dt_local(event_date, et[0], et[1])
                        out["confidence"] = 1.0
                    elif st is not None:
                        out["start"] = iso_dt_local(event_date, st[0], st[1])
                        start_dt = datetime.combine(event_date, time(st[0], st[1]), tzinfo=LOCAL_TZ)
                        end_dt = start_dt + timedelta(minutes=60)
                        out["end"] = end_dt.isoformat()
                        out["confidence"] = 1.0
                    else:
                        out["start"] = iso_dt_local(event_date, 12, 0)
                        out["end"] = iso_dt_local(event_date, 15, 0)
                        out["confidence"] = 0.7

        else:
            out["type"] = it_type or "unknown"

        normalized.append(out)

    return normalized


# -----------------------------------------------------------------------------
# Duplicate check (same type + title + due_date for task, or type + title + start for event)
# -----------------------------------------------------------------------------
def item_exists(cur: sqlite3.Cursor, it: dict) -> bool:
    """Return True if an item with same type, title, and key date already exists."""
    it_type = it.get("type") or ""
    title = it.get("title") or ""
    if it_type == "task":
        due = it.get("due_date")
        if due is None:
            return True
        cur.execute(
            "SELECT 1 FROM items WHERE type = ? AND title = ? AND due_date = ? LIMIT 1",
            (it_type, title, due),
        )
    else:
        start = it.get("start")
        if start is None:
            return True
        cur.execute(
            "SELECT 1 FROM items WHERE type = ? AND title = ? AND start = ? LIMIT 1",
            (it_type, title, start),
        )
    return cur.fetchone() is not None


# -----------------------------------------------------------------------------
# API: ingest
# -----------------------------------------------------------------------------
@app.on_event("startup")
def startup() -> None:
    global SERVER_BOOT_ID, SERVER_STARTED_AT
    SERVER_BOOT_ID = str(uuid4())
    SERVER_STARTED_AT = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    init_db()


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    await websocket.send_json({"type": "server_meta", "data": {"boot_id": SERVER_BOOT_ID, "started_at": SERVER_STARTED_AT}})
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


@app.get("/chat/messages")
def list_chat_messages():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, sender, text, created_at
        FROM messages
        ORDER BY datetime(created_at) ASC, id ASC
        LIMIT 500
        """
    )
    rows = cur.fetchall()
    conn.close()
    out = []
    for r in rows:
        out.append({
            "id": int(r[0]),
            "sender": r[1] or "Unknown",
            "text": r[2],
            "created_at": r[3],
        })
    return {"messages": out}


@app.get("/meta")
def get_meta():
    return {"boot_id": SERVER_BOOT_ID, "started_at": SERVER_STARTED_AT}


@app.post("/chat/send")
async def chat_send(req: ChatSendRequest):
    sender = (req.sender or "").strip() or "User"
    text = (req.text or "").strip()
    logger.info("POST /chat/send payload sender=%s text=%s", sender, text)

    now_utc = _to_utc_iso(datetime.now(timezone.utc))
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO messages(sender, text, created_at) VALUES(?, ?, ?)",
        (sender, text, now_utc),
    )
    message_id = int(cur.lastrowid)
    logger.info("Inserted message id=%s", message_id)
    conn.commit()
    conn.close()

    message_payload = {
        "id": message_id,
        "sender": sender,
        "text": text,
        "created_at": now_utc,
    }
    logger.info("WS broadcast type=chat_message")
    await ws_manager.broadcast({"type": "chat_message", "data": message_payload})

    tasks: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    err: str | None = None
    try:
        extracted = call_ollama_chat_extract(text, model=OLLAMA_MODEL)
        normalized = normalize_ai_suggestions_for_message(message_id, text, extracted)
        tasks = normalized["tasks"]
        events = normalized["events"]
    except Exception as e:
        err = str(e)

    pending_ai_suggestions[message_id] = {"tasks": tasks, "events": events}
    ai_data = {
        "message_id": message_id,
        "tasks": tasks,
        "events": events,
        "error": err,
    }
    ai_payload = {
        "type": "ai_suggestions",
        "data": ai_data,
        # Backward-compatible top-level keys.
        "message_id": message_id,
        "tasks": tasks,
        "events": events,
        "error": err,
    }
    logger.info("Broadcast ai_suggestions payload=%s", ai_payload)
    logger.info("WS broadcast type=ai_suggestions")
    await ws_manager.broadcast(ai_payload)

    saved_tasks: list[dict[str, Any]] = []
    saved_events: list[dict[str, Any]] = []
    if req.auto_confirm:
        now_utc_confirm = _to_utc_iso(datetime.now(timezone.utc))
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        for t in tasks:
            if isinstance(t, dict):
                saved_tasks.append(_persist_task_row(cur, t, now_utc_confirm))
        for e in events:
            if isinstance(e, dict):
                saved_events.append(_persist_event_row(cur, e, now_utc_confirm))
        conn.commit()
        conn.close()
        if saved_tasks:
            await ws_manager.broadcast({"type": "tasks_confirmed", "data": {"tasks": saved_tasks}, "tasks": saved_tasks})
        if saved_events:
            await ws_manager.broadcast({"type": "events_confirmed", "data": {"events": saved_events}, "events": saved_events})
    return {
        "ok": True,
        "message": message_payload,
        "suggestions": {"tasks": tasks, "events": events},
        "confirmed": {"tasks": saved_tasks, "events": saved_events} if req.auto_confirm else {"tasks": [], "events": []},
        "error": err,
    }


@app.post("/admin/clear")
def admin_clear():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM items")
    items_deleted = cur.rowcount
    cur.execute("DELETE FROM tasks")
    tasks_deleted = cur.rowcount
    cur.execute("DELETE FROM events")
    events_deleted = cur.rowcount
    cur.execute("DELETE FROM messages")
    messages_deleted = cur.rowcount
    conn.commit()
    conn.close()
    pending_ai_suggestions.clear()
    return {
        "ok": True,
        "deleted": {
            "messages": messages_deleted,
            "tasks": tasks_deleted,
            "events": events_deleted,
            "items": items_deleted,
        },
    }


@app.post("/dev/reset")
def dev_reset():
    if os.getenv("ENABLE_DEV_RESET", "0").lower() not in {"1", "true", "yes"}:
        return {"ok": False, "error": "dev reset disabled"}
    return admin_clear()


@app.post("/ingest")
def ingest(req: IngestRequest):
    """
    Save raw message, call Ollama for extraction, parse JSON, normalize items,
    convert weekdays to dates (Asia/Qyzylorda), apply confidence and dedup, return saved items.
    On LLM/parse errors returns { "ok": false, "error": "...", "raw_model_output": "..." }.
    """
    now_utc = datetime.now(timezone.utc).isoformat()

    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("INSERT INTO messages(text, created_at) VALUES(?, ?)", (req.text, now_utc))
        message_id = cur.lastrowid
        conn.commit()
    except Exception as e:
        return {"ok": False, "error": f"Database error saving message: {e}", "raw_model_output": ""}

    raw = ""
    try:
        prompt = build_prompt(req.text)
        raw = call_ollama(req.model, prompt)
    except Exception as e:
        conn.close()
        return {"ok": False, "error": str(e), "raw_model_output": raw}

    try:
        json_str = extract_first_json_object(raw)
        parsed = json.loads(json_str)
    except Exception as e:
        conn.close()
        return {"ok": False, "error": str(e), "raw_model_output": raw}

    items = parsed.get("items", [])
    if not isinstance(items, list):
        items = []

    normalized = normalize_and_fill_dates(items)
    saved = []

    for it in normalized:
        it_type = (it.get("type") or "").strip()
        title = (it.get("title") or "").strip() or "Untitled"
        due_date = it.get("due_date")
        start = it.get("start")
        end = it.get("end")
        tz = it.get("timezone")
        priority = it.get("priority") or "medium"
        assignee_name = it.get("assignee_name")
        confidence = it.get("confidence")
        if confidence is None:
            confidence = 0.7
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.7
        confidence = max(0.0, min(1.0, confidence))

        # Skip task without due_date; skip event without start
        if it_type == "task" and due_date is None:
            continue
        if it_type == "event" and start is None:
            continue

        if it_type == "event":
            start, end = normalize_event_window_to_utc(start, end)
            if start is None:
                continue
            it["start"] = start
            it["end"] = end
            tz = "UTC"

        if item_exists(cur, it):
            continue

        cur.execute(
            """
            INSERT INTO items(message_id, type, title, due_date, start, end, timezone, priority, assignee_name, confidence, raw_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (message_id, it_type, title, due_date, start, end, tz, priority, assignee_name, confidence, json.dumps(it, ensure_ascii=False), now_utc),
        )
        row_id = cur.lastrowid
        saved.append({
            "id": row_id,
            "type": it_type,
            "title": title,
            "due_date": due_date,
            "start": start,
            "end": end,
            "timezone": tz,
            "priority": priority,
            "assignee_name": assignee_name,
            "confidence": confidence,
            "created_at": now_utc,
        })

    conn.commit()
    conn.close()

    return {"ok": True, "message_id": message_id, "items": saved}


def _persist_task_row(cur: sqlite3.Cursor, t: dict[str, Any], now_utc: str) -> dict[str, Any]:
    title = str(t.get("title") or "").strip() or "Untitled"
    assignee = str(t.get("assignee") or "Team").strip() or "Team"
    due_at = t.get("due_at")
    priority = str(t.get("priority") or "medium").lower()
    message_id = int(t.get("message_id")) if t.get("message_id") is not None else None
    due_date = None
    if isinstance(due_at, str):
        dt = parse_datetime_any(due_at)
        if dt:
            due_date = dt.date().isoformat()
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", due_at.strip()):
            due_date = due_at.strip()[:10]

    cur.execute(
        """
        INSERT INTO tasks(title, due_at, priority, status, assignee, message_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (title, due_at, priority, "Not started", assignee, message_id, now_utc),
    )
    tid = int(cur.lastrowid)

    cur.execute(
        """
        INSERT INTO items(message_id, type, title, due_date, start, end, timezone, priority, assignee_name, confidence, raw_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (message_id, "task", title, due_date, None, None, "UTC", priority, assignee, float(t.get("confidence") or 0.8), json.dumps(t, ensure_ascii=False), now_utc),
    )
    return {
        "id": tid,
        "title": title,
        "assignee": assignee,
        "due_at": due_at,
        "priority": priority,
        "status": "Not started",
        "message_id": message_id,
        "created_at": now_utc,
    }


def _persist_event_row(cur: sqlite3.Cursor, e: dict[str, Any], now_utc: str) -> dict[str, Any]:
    title = str(e.get("title") or "").strip() or "Untitled"
    start_at = e.get("start_at")
    end_at = e.get("end_at")
    start_at, end_at = normalize_event_window_to_utc(start_at, end_at)
    attendees = e.get("attendees") if isinstance(e.get("attendees"), list) else []
    attendees_json = json.dumps([str(x).strip() for x in attendees if str(x).strip()], ensure_ascii=False)
    message_id = int(e.get("message_id")) if e.get("message_id") is not None else None

    cur.execute(
        """
        INSERT INTO events(title, start_at, end_at, attendees, message_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (title, start_at, end_at, attendees_json, message_id, now_utc),
    )
    eid = int(cur.lastrowid)

    cur.execute(
        """
        INSERT INTO items(message_id, type, title, due_date, start, end, timezone, priority, assignee_name, confidence, raw_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (message_id, "event", title, None, start_at, end_at, "UTC", "medium", None, float(e.get("confidence") or 0.8), json.dumps(e, ensure_ascii=False), now_utc),
    )
    return {
        "id": eid,
        "title": title,
        "start_at": start_at,
        "end_at": end_at,
        "attendees": json.loads(attendees_json),
        "message_id": message_id,
        "created_at": now_utc,
    }


configure_meeting_summary_context(
    db_path=DB_PATH,
    resolve_deadline=resolve_deadline,
    resolve_event_window=resolve_event_window,
    parse_name_tokens=parse_name_tokens,
    parse_member_names=parse_member_names,
    persist_task_row=_persist_task_row,
    persist_event_row=_persist_event_row,
    ws_broadcast=ws_manager.broadcast,
    extract_first_json_object=extract_first_json_object,
)


@app.post("/tasks/confirm")
async def confirm_tasks(req: TaskConfirmRequest):
    now_utc = _to_utc_iso(datetime.now(timezone.utc))
    tasks = req.tasks
    if not tasks and req.message_id in pending_ai_suggestions:
        tasks = pending_ai_suggestions[req.message_id].get("tasks") or []
    for t in tasks:
        t["message_id"] = req.message_id

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    saved: list[dict[str, Any]] = []
    for t in tasks:
        if isinstance(t, dict):
            saved.append(_persist_task_row(cur, t, now_utc))
    conn.commit()
    conn.close()

    await ws_manager.broadcast({"type": "tasks_confirmed", "data": {"tasks": saved}, "tasks": saved})
    logger.info("WS broadcast type=tasks_confirmed")
    for t in saved:
        await ws_manager.broadcast({"type": "task_confirmed", "data": {"task": t}, "task": t})
        logger.info("WS broadcast type=task_confirmed")
    return {"ok": True, "tasks": saved}


@app.post("/events/confirm")
async def confirm_events(req: EventConfirmRequest):
    now_utc = _to_utc_iso(datetime.now(timezone.utc))
    events = req.events
    if not events and req.message_id in pending_ai_suggestions:
        events = pending_ai_suggestions[req.message_id].get("events") or []
    for e in events:
        e["message_id"] = req.message_id

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    saved: list[dict[str, Any]] = []
    for e in events:
        if isinstance(e, dict):
            saved.append(_persist_event_row(cur, e, now_utc))
    conn.commit()
    conn.close()

    await ws_manager.broadcast({"type": "events_confirmed", "data": {"events": saved}, "events": saved})
    logger.info("WS broadcast type=events_confirmed")
    for e in saved:
        await ws_manager.broadcast({"type": "event_confirmed", "data": {"event": e}, "event": e})
        logger.info("WS broadcast type=event_confirmed")
    return {"ok": True, "events": saved}


# -----------------------------------------------------------------------------
# API: list items (all), tasks only, events only (for frontend)
# -----------------------------------------------------------------------------
def _row_to_item(r: tuple) -> dict:
    """Map DB row to API item dict."""
    item = {
        "id": r[0],
        "message_id": r[1],
        "type": r[2],
        "title": r[3],
        "due_date": r[4],
        "start": r[5],
        "end": r[6],
        "timezone": r[7],
        "priority": r[8],
        "assignee_name": r[9],
        "confidence": r[10],
        "created_at": r[11],
    }
    if item["type"] == "event":
        start, end = normalize_event_window_to_utc(item["start"], item["end"])
        item["start"] = start
        item["end"] = end
        item["timezone"] = "UTC"
    return item


def _dedupe_items(items: list[dict]) -> list[dict]:
    """Remove duplicated task/event records by semantic keys for cleaner UI."""
    seen: set[tuple[str, str, str]] = set()
    out: list[dict] = []
    for it in items:
        if it.get("type") == "task":
            key = (
                "task",
                str(it.get("title", "")).strip().lower(),
                f"{str(it.get('due_date') or '')}|{str(it.get('assignee_name') or '').strip().lower()}",
            )
        else:
            key = ("event", str(it.get("title", "")).strip().lower(), str(it.get("start") or ""))
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


@app.get("/items")
def list_items():
    """Return last 50 created items (newest first)."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT id, message_id, type, title, due_date, start, end, timezone, priority, assignee_name, confidence, created_at
        FROM items
        ORDER BY id DESC
        LIMIT 50
    """)
    rows = cur.fetchall()
    conn.close()
    return _dedupe_items([_row_to_item(r) for r in rows])


@app.get("/tasks")
def list_tasks():
    """Return tasks only (for task list UI). Sorted by due_date soonest first, then by id."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, message_id, title, due_at, priority, assignee, created_at
        FROM tasks
        ORDER BY due_at IS NULL, due_at ASC, id DESC
        LIMIT 200
        """
    )
    task_rows = cur.fetchall()
    rows: list[dict[str, Any]] = []
    for r in task_rows:
        due_date = None
        due_at = r[3]
        if r[3]:
            dt = parse_datetime_any(r[3])
            if dt:
                due_date = dt.date().isoformat()
            elif isinstance(r[3], str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", r[3].strip()):
                due_date = r[3].strip()[:10]
        rows.append(
            {
                "id": r[0],
                "message_id": r[1],
                "type": "task",
                "title": r[2],
                "due_date": due_date,
                "due_at": due_at,
                "start": None,
                "end": None,
                "timezone": "LOCAL",
                "priority": r[4] or "medium",
                "assignee_name": r[5],
                "confidence": 0.9,
                "created_at": r[6],
            }
        )

    if not rows:
        cur.execute(
            """
            SELECT id, message_id, type, title, due_date, start, end, timezone, priority, assignee_name, confidence, created_at
            FROM items
            WHERE type = 'task'
            ORDER BY due_date IS NULL, due_date ASC, id DESC
            LIMIT 200
            """
        )
        rows = [_row_to_item(r) for r in cur.fetchall()]
    conn.close()
    return _dedupe_items(rows)

@app.get("/events")
def list_events():
    """Return calendar events only (for calendar UI). Sorted by start time ascending."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, message_id, title, start_at, end_at, attendees, created_at
        FROM events
        ORDER BY start_at ASC, id DESC
        LIMIT 200
        """
    )
    event_rows = cur.fetchall()
    rows: list[dict[str, Any]] = []
    for r in event_rows:
        attendees = []
        if r[5]:
            try:
                parsed = json.loads(r[5])
                if isinstance(parsed, list):
                    attendees = [str(x) for x in parsed if str(x).strip()]
            except Exception:
                attendees = []
        rows.append(
            {
                "id": r[0],
                "message_id": r[1],
                "type": "event",
                "title": r[2],
                "due_date": None,
                "start": r[3],
                "end": r[4],
                "timezone": "UTC",
                "priority": "medium",
                "assignee_name": ", ".join(attendees) if attendees else None,
                "confidence": 0.9,
                "created_at": r[6],
            }
        )
    if not rows:
        cur.execute(
            """
            SELECT id, message_id, type, title, due_date, start, end, timezone, priority, assignee_name, confidence, created_at
            FROM items
            WHERE type = 'event'
            ORDER BY start ASC, id DESC
            LIMIT 200
            """
        )
        rows = [_row_to_item(r) for r in cur.fetchall()]
    conn.close()
    return _dedupe_items(rows)
