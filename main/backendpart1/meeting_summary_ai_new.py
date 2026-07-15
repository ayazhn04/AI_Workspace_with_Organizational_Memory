import json
import os
import re
import sqlite3
import logging
import subprocess
import sys
from pathlib import Path
from uuid import uuid4
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

import requests
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

router = APIRouter(prefix="/meetings", tags=["meetings"])

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
logger = logging.getLogger("uvicorn.error")


@dataclass
class MeetingContext:
    db_path: str = "tasks.db"
    resolve_deadline: Callable[[str], str | None] | None = None
    resolve_event_window: Callable[[dict[str, Any]], tuple[str | None, str | None]] | None = None
    parse_name_tokens: Callable[[str], list[str]] | None = None
    parse_member_names: Callable[[str], list[str]] | None = None
    persist_task_row: Callable[[sqlite3.Cursor, dict[str, Any], str], dict[str, Any]] | None = None
    persist_event_row: Callable[[sqlite3.Cursor, dict[str, Any], str], dict[str, Any]] | None = None
    ws_broadcast: Callable[[dict[str, Any]], Awaitable[None]] | None = None
    extract_first_json_object: Callable[[str], str] | None = None


ctx = MeetingContext()
pending_meeting_suggestions: dict[int, dict[str, Any]] = {}


class MeetingCreateRequest(BaseModel):
    title: str
    transcript_text: str
    model: str | None = None
    auto_confirm: bool = True


class MeetingConfirmRequest(BaseModel):
    tasks: list[dict[str, Any]] = Field(default_factory=list)
    events: list[dict[str, Any]] = Field(default_factory=list)


def configure_meeting_summary_context(
    *,
    db_path: str,
    resolve_deadline: Callable[[str], str | None],
    resolve_event_window: Callable[[dict[str, Any]], tuple[str | None, str | None]],
    parse_name_tokens: Callable[[str], list[str]],
    parse_member_names: Callable[[str], list[str]],
    persist_task_row: Callable[[sqlite3.Cursor, dict[str, Any], str], dict[str, Any]],
    persist_event_row: Callable[[sqlite3.Cursor, dict[str, Any], str], dict[str, Any]],
    ws_broadcast: Callable[[dict[str, Any]], Awaitable[None]],
    extract_first_json_object: Callable[[str], str],
) -> None:
    ctx.db_path = db_path
    ctx.resolve_deadline = resolve_deadline
    ctx.resolve_event_window = resolve_event_window
    ctx.parse_name_tokens = parse_name_tokens
    ctx.parse_member_names = parse_member_names
    ctx.persist_task_row = persist_task_row
    ctx.persist_event_row = persist_event_row
    ctx.ws_broadcast = ws_broadcast
    ctx.extract_first_json_object = extract_first_json_object


def ensure_meeting_tables(cur: sqlite3.Cursor) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS meetings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER,
            title TEXT NOT NULL,
            transcript_text TEXT NOT NULL,
            summary TEXT,
            decisions_json TEXT,
            suggestions_json TEXT,
            status TEXT NOT NULL DEFAULT 'processing',
            error_message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(message_id) REFERENCES messages(id)
        )
        """
    )
    cur.execute("PRAGMA table_info(meetings)")
    columns = {row[1] for row in cur.fetchall()}
    if "message_id" not in columns:
        cur.execute("ALTER TABLE meetings ADD COLUMN message_id INTEGER")


def _now_utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _get_conn() -> sqlite3.Connection:
    return sqlite3.connect(ctx.db_path, timeout=30)


def _uploads_dir() -> Path:
    base = Path(ctx.db_path).resolve().parent
    out = base / "uploads"
    out.mkdir(parents=True, exist_ok=True)
    return out


def _transcribe_with_local_script(file_path: str) -> str:
    script_path = Path(__file__).resolve().parent.parent / "meeting summary ai new" / "scripts" / "transcribe.py"
    if not script_path.exists():
        raise RuntimeError(f"Transcribe script not found: {script_path}")
    python_exe = os.getenv("WHISPER_PYTHON") or sys.executable
    model_size = os.getenv("WHISPER_MODEL", "small")
    proc = subprocess.run(
        [python_exe, str(script_path), file_path, model_size],
        capture_output=True,
        text=True,
        timeout=1800,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "Transcription failed").strip())
    try:
        payload = json.loads((proc.stdout or "").strip())
    except Exception as ex:
        raise RuntimeError(f"Transcription output is not valid JSON: {ex}") from ex
    text = str(payload.get("text") or "").strip()
    if not text:
        raise RuntimeError("Transcript is empty")
    return text


def _extract_time_tokens(text: str) -> list[str]:
    return re.findall(r"\b(\d{1,2}:\d{2})\b", text or "")


def _extract_weekday(text: str) -> str | None:
    m = re.search(
        r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)\b",
        text or "",
        flags=re.I,
    )
    return m.group(1) if m else None


def _to_float(v: Any, fallback: float = 0.7) -> float:
    try:
        f = float(v)
    except Exception:
        f = fallback
    return max(0.0, min(1.0, f))


def _transcript_summary_fallback(transcript_text: str) -> str:
    text = re.sub(r"\s+", " ", (transcript_text or "").strip())
    if not text:
        return ""
    parts = re.split(r"(?<=[.!?])\s+", text)
    joined = " ".join([p.strip() for p in parts[:2] if p.strip()]).strip()
    if not joined:
        joined = text
    return joined[:260].strip()


def _cleanup_task_title(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return ""
    t = re.sub(r"\b(hello|hi|hey|everyone|team|today we have a meeting)\b[:,]?\s*", "", t, flags=re.I)
    t = re.sub(r"\b(by|before|until)\b.+$", "", t, flags=re.I)
    t = re.sub(r"\b(today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun)\b.*$", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" .,-:")
    words = t.split()
    if len(words) > 9:
        t = " ".join(words[:9]).strip()
    return t


def _ollama_meeting_extract(transcript_text: str, model: str | None = None) -> dict[str, Any]:
    prompt = f"""You summarize meeting transcripts and extract actionable suggestions.
Return ONLY strict JSON with keys:
summary (string),
decisions (array of strings),
tasks (array of objects),
events (array of objects).

Task object keys:
title, assignee, due_text, priority, confidence, evidence

Event object keys:
title, start_text, end_text, attendees, confidence, evidence

Rules:
- First, create a concise summary from transcript text.
- Rewrite tasks into short command style (2-7 words), e.g. "Finish slides".
- Never copy whole spoken sentence as task title.
- If assignee is in transcript, include exact name.
- Keep due_text short, e.g. "Friday", "26.02 22:00", "tomorrow 15:00".
- Events should have short titles.

No markdown and no extra text.

Transcript:
<<<
{transcript_text}
>>>"""
    payload = {
        "model": model or OLLAMA_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": "Extract meeting summary, decisions, tasks and events into strict JSON."},
            {"role": "user", "content": prompt},
        ],
    }
    r = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=120)
    r.raise_for_status()
    data = r.json()
    content = ((data.get("message") or {}).get("content") or "").strip()
    json_text = ctx.extract_first_json_object(content) if ctx.extract_first_json_object else content
    parsed = json.loads(json_text)
    if not isinstance(parsed, dict):
        return {"summary": "", "decisions": [], "tasks": [], "events": []}
    return {
        "summary": str(parsed.get("summary") or "").strip(),
        "decisions": [str(x).strip() for x in (parsed.get("decisions") or []) if str(x).strip()],
        "tasks": parsed.get("tasks") if isinstance(parsed.get("tasks"), list) else [],
        "events": parsed.get("events") if isinstance(parsed.get("events"), list) else [],
    }


def _fallback_tasks_from_transcript(meeting_id: int, transcript_text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not ctx.resolve_deadline:
        return out
    for segment in re.split(r"[.;\n]+", transcript_text or ""):
        segment = segment.strip()
        if not segment:
            continue
        if not re.search(r"\b(will|should|need to|please|must|finish|prepare|submit|send|review|complete)\b", segment, flags=re.I):
            continue
        names = []
        if ctx.parse_name_tokens:
            names = ctx.parse_name_tokens(segment)
        if not names and ctx.parse_member_names:
            names = ctx.parse_member_names(segment)
        if not names:
            continue
        due_at = ctx.resolve_deadline(segment)
        title = _cleanup_task_title(segment)
        if not title:
            continue
        for person in names:
            out.append(
                {
                    "title": title,
                    "assignee": person,
                    "due_at": due_at,
                    "priority": "medium",
                    "confidence": 0.6,
                    "evidence": segment[:160],
                    "meeting_id": meeting_id,
                }
            )
    return out


def _fallback_events_from_transcript(meeting_id: int, transcript_text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not ctx.resolve_event_window:
        return out
    for segment in re.split(r"[.;\n]+", transcript_text or ""):
        segment = segment.strip()
        if not segment:
            continue
        if not re.search(r"\b(meeting|sync|call|review|standup|demo)\b", segment, flags=re.I):
            continue
        weekday = _extract_weekday(segment)
        if not weekday:
            continue
        times = _extract_time_tokens(segment)
        raw = {
            "title": segment[:100],
            "start_day": weekday,
            "start_time": times[0] if times else None,
            "end_time": times[1] if len(times) > 1 else None,
        }
        start_at, end_at = ctx.resolve_event_window(raw)
        if not start_at:
            continue
        attendees = ctx.parse_member_names(segment) if ctx.parse_member_names else []
        out.append(
            {
                "title": "Meeting",
                "start_at": start_at,
                "end_at": end_at,
                "attendees": attendees,
                "confidence": 0.6,
                "evidence": segment[:160],
                "meeting_id": meeting_id,
            }
        )
    return out


def _normalize_meeting_suggestions(meeting_id: int, transcript_text: str, extracted: dict[str, Any]) -> dict[str, Any]:
    tasks_out: list[dict[str, Any]] = []
    events_out: list[dict[str, Any]] = []

    for raw_task in extracted.get("tasks") or []:
        if not isinstance(raw_task, dict):
            continue
        title = _cleanup_task_title(str(raw_task.get("title") or "").strip())
        if not title:
            continue
        evidence = str(raw_task.get("evidence") or "").strip()
        due_text = str(raw_task.get("due_text") or "").strip()
        source_for_due = " ".join([due_text, evidence, title]).strip()
        due_at = ctx.resolve_deadline(source_for_due) if ctx.resolve_deadline else None

        assignee = str(raw_task.get("assignee") or "").strip().replace("@", "")
        if not assignee:
            names = ctx.parse_name_tokens(source_for_due) if ctx.parse_name_tokens else []
            if not names and ctx.parse_member_names:
                names = ctx.parse_member_names(source_for_due)
            if not names and ctx.parse_name_tokens:
                names = ctx.parse_name_tokens(transcript_text)
            assignee = names[0] if names else "Team"

        tasks_out.append(
            {
                "title": title,
                "assignee": assignee,
                "due_at": due_at,
                "priority": str(raw_task.get("priority") or "medium").lower(),
                "confidence": _to_float(raw_task.get("confidence"), 0.7),
                "evidence": evidence[:160],
                "meeting_id": meeting_id,
            }
        )

    for raw_event in extracted.get("events") or []:
        if not isinstance(raw_event, dict):
            continue
        title = str(raw_event.get("title") or "").strip()[:80]
        if not title:
            continue
        start_text = str(raw_event.get("start_text") or "").strip()
        end_text = str(raw_event.get("end_text") or "").strip()
        evidence = str(raw_event.get("evidence") or "").strip()
        combined = " ".join([start_text, end_text, evidence, title]).strip()
        weekday = _extract_weekday(combined)
        times = _extract_time_tokens(combined)
        raw = {
            "title": title,
            "start_day": weekday,
            "start_time": times[0] if times else None,
            "end_time": times[1] if len(times) > 1 else None,
        }
        start_at, end_at = (ctx.resolve_event_window(raw) if ctx.resolve_event_window else (None, None))
        if not start_at:
            continue
        attendees = raw_event.get("attendees") if isinstance(raw_event.get("attendees"), list) else []
        attendees_clean = [str(a).strip().replace("@", "") for a in attendees if str(a).strip()]
        if not attendees_clean and ctx.parse_name_tokens:
            attendees_clean = ctx.parse_name_tokens(combined)
        if not attendees_clean and ctx.parse_member_names:
            attendees_clean = ctx.parse_member_names(transcript_text)
        events_out.append(
            {
                "title": title,
                "start_at": start_at,
                "end_at": end_at,
                "attendees": attendees_clean,
                "confidence": _to_float(raw_event.get("confidence"), 0.7),
                "evidence": evidence[:160],
                "meeting_id": meeting_id,
            }
        )

    if not tasks_out:
        tasks_out = _fallback_tasks_from_transcript(meeting_id, transcript_text)
    if not events_out:
        events_out = _fallback_events_from_transcript(meeting_id, transcript_text)

    summary = str(extracted.get("summary") or "").strip()
    if not summary:
        summary = _transcript_summary_fallback(transcript_text)
    return {
        "summary": summary,
        "decisions": [str(x).strip() for x in (extracted.get("decisions") or []) if str(x).strip()],
        "tasks": tasks_out,
        "events": events_out,
    }


def _parse_meeting_row(row: tuple[Any, ...]) -> dict[str, Any]:
    decisions = []
    suggestions = {"tasks": [], "events": []}
    if row[5]:
        try:
            parsed = json.loads(row[5])
            if isinstance(parsed, list):
                decisions = [str(x) for x in parsed if str(x).strip()]
        except Exception:
            decisions = []
    if row[6]:
        try:
            parsed = json.loads(row[6])
            if isinstance(parsed, dict):
                suggestions = {
                    "tasks": parsed.get("tasks") if isinstance(parsed.get("tasks"), list) else [],
                    "events": parsed.get("events") if isinstance(parsed.get("events"), list) else [],
                }
        except Exception:
            suggestions = {"tasks": [], "events": []}
    return {
        "id": int(row[0]),
        "message_id": row[1],
        "title": row[2],
        "transcript_text": row[3],
        "summary": row[4] or "",
        "decisions": decisions,
        "tasks": suggestions["tasks"],
        "events": suggestions["events"],
        "status": row[7],
        "error_message": row[8],
        "created_at": row[9],
        "updated_at": row[10],
    }


async def _create_meeting_from_transcript(
    *,
    title: str,
    transcript_text: str,
    model: str | None,
    auto_confirm: bool,
) -> dict[str, Any]:
    now_utc = _now_utc_iso()
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO messages(sender, text, created_at) VALUES(?, ?, ?)",
        ("Meeting", transcript_text, now_utc),
    )
    message_id = int(cur.lastrowid)
    cur.execute(
        """
        INSERT INTO meetings(message_id, title, transcript_text, summary, decisions_json, suggestions_json, status, error_message, created_at, updated_at)
        VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (message_id, title, transcript_text, "", "[]", '{"tasks":[],"events":[]}', "processing", None, now_utc, now_utc),
    )
    meeting_id = int(cur.lastrowid)
    conn.commit()

    summary = ""
    decisions: list[str] = []
    tasks: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    error: str | None = None

    try:
        extracted = _ollama_meeting_extract(transcript_text, model=model)
        normalized = _normalize_meeting_suggestions(meeting_id, transcript_text, extracted)
        summary = normalized["summary"]
        decisions = normalized["decisions"]
        tasks = normalized["tasks"]
        events = normalized["events"]
    except Exception as ex:
        error = str(ex)
        fallback = _normalize_meeting_suggestions(meeting_id, transcript_text, {"summary": "", "decisions": [], "tasks": [], "events": []})
        tasks = fallback["tasks"]
        events = fallback["events"]

    suggestions_json = json.dumps({"tasks": tasks, "events": events}, ensure_ascii=False)
    decisions_json = json.dumps(decisions, ensure_ascii=False)
    status = "failed" if error else "done"
    updated_at = _now_utc_iso()
    cur.execute(
        """
        UPDATE meetings
        SET summary = ?, decisions_json = ?, suggestions_json = ?, status = ?, error_message = ?, updated_at = ?
        WHERE id = ?
        """,
        (summary, decisions_json, suggestions_json, status, error, updated_at, meeting_id),
    )
    conn.commit()
    cur.execute(
        """
        SELECT id, message_id, title, transcript_text, summary, decisions_json, suggestions_json, status, error_message, created_at, updated_at
        FROM meetings
        WHERE id = ?
        """,
        (meeting_id,),
    )
    row = cur.fetchone()
    conn.close()

    pending_meeting_suggestions[meeting_id] = {"tasks": tasks, "events": events}
    payload_data = {
        "meeting_id": meeting_id,
        "summary": summary,
        "decisions": decisions,
        "tasks": tasks,
        "events": events,
        "error": error,
    }
    if ctx.ws_broadcast:
        logger.info("WS broadcast type=meeting_ai_suggestions")
        await ctx.ws_broadcast(
            {
                "type": "meeting_ai_suggestions",
                "data": payload_data,
                "meeting_id": meeting_id,
                "summary": summary,
                "decisions": decisions,
                "tasks": tasks,
                "events": events,
                "error": error,
            }
        )
    saved_tasks: list[dict[str, Any]] = []
    saved_events: list[dict[str, Any]] = []
    if auto_confirm and ctx.persist_task_row and ctx.persist_event_row:
        conn = _get_conn()
        cur = conn.cursor()
        now_utc_confirm = _now_utc_iso()
        for t in tasks:
            if not isinstance(t, dict):
                continue
            t["message_id"] = message_id
            t["meeting_id"] = meeting_id
            saved_tasks.append(ctx.persist_task_row(cur, t, now_utc_confirm))
        for e in events:
            if not isinstance(e, dict):
                continue
            e["message_id"] = message_id
            e["meeting_id"] = meeting_id
            saved_events.append(ctx.persist_event_row(cur, e, now_utc_confirm))
        conn.commit()
        conn.close()
        if ctx.ws_broadcast:
            if saved_tasks:
                await ctx.ws_broadcast({"type": "tasks_confirmed", "data": {"tasks": saved_tasks}, "tasks": saved_tasks})
            if saved_events:
                await ctx.ws_broadcast({"type": "events_confirmed", "data": {"events": saved_events}, "events": saved_events})

    return {
        "ok": True,
        "meeting": _parse_meeting_row(row) if row else {"id": meeting_id},
        "data": payload_data,
        "confirmed": {"tasks": saved_tasks, "events": saved_events},
    }


@router.post("/create")
async def create_meeting(req: MeetingCreateRequest):
    title = (req.title or "").strip() or "Untitled Meeting"
    transcript_text = (req.transcript_text or "").strip()
    if not transcript_text:
        raise HTTPException(status_code=400, detail="transcript_text is required")
    return await _create_meeting_from_transcript(
        title=title,
        transcript_text=transcript_text,
        model=req.model,
        auto_confirm=bool(req.auto_confirm),
    )


@router.post("/upload")
async def upload_meeting(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    model: str | None = Form(default=None),
    auto_confirm: bool = Form(default=True),
):
    filename = file.filename or f"meeting-{uuid4()}.bin"
    ext = Path(filename).suffix.lower()
    allowed = {".mp4", ".m4a", ".mp3", ".wav", ".webm"}
    if ext not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported file type. Allowed: mp4, m4a, mp3, wav, webm")
    save_name = f"{uuid4()}{ext}"
    target = _uploads_dir() / save_name
    content = await file.read()
    target.write_bytes(content)
    try:
        transcript_text = _transcribe_with_local_script(str(target))
    except Exception as ex:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {ex}") from ex
    return await _create_meeting_from_transcript(
        title=(title or Path(filename).stem or "Uploaded Meeting"),
        transcript_text=transcript_text,
        model=model,
        auto_confirm=bool(auto_confirm),
    )


@router.get("")
def list_meetings():
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, message_id, title, transcript_text, summary, decisions_json, suggestions_json, status, error_message, created_at, updated_at
        FROM meetings
        ORDER BY id DESC
        LIMIT 200
        """
    )
    rows = cur.fetchall()
    conn.close()
    return {"meetings": [_parse_meeting_row(r) for r in rows]}


@router.get("/{id}")
def get_meeting(id: int):
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, message_id, title, transcript_text, summary, decisions_json, suggestions_json, status, error_message, created_at, updated_at
        FROM meetings
        WHERE id = ?
        """,
        (id,),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return _parse_meeting_row(row)


@router.post("/{id}/confirm")
async def confirm_meeting_suggestions(id: int, req: MeetingConfirmRequest):
    if not ctx.persist_task_row or not ctx.persist_event_row:
        raise HTTPException(status_code=500, detail="Meeting module is not configured")

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("SELECT message_id, suggestions_json FROM meetings WHERE id = ?", (id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Meeting not found")

    stored_tasks: list[dict[str, Any]] = []
    stored_events: list[dict[str, Any]] = []
    message_id = int(row[0]) if row[0] is not None else None
    if row[1]:
        try:
            parsed = json.loads(row[1])
            if isinstance(parsed, dict):
                stored_tasks = parsed.get("tasks") if isinstance(parsed.get("tasks"), list) else []
                stored_events = parsed.get("events") if isinstance(parsed.get("events"), list) else []
        except Exception:
            stored_tasks = []
            stored_events = []

    tasks = req.tasks or pending_meeting_suggestions.get(id, {}).get("tasks") or stored_tasks
    events = req.events or pending_meeting_suggestions.get(id, {}).get("events") or stored_events

    now_utc = _now_utc_iso()
    saved_tasks: list[dict[str, Any]] = []
    saved_events: list[dict[str, Any]] = []
    for t in tasks:
        if not isinstance(t, dict):
            continue
        t["meeting_id"] = id
        t["message_id"] = message_id
        saved_tasks.append(ctx.persist_task_row(cur, t, now_utc))
    for e in events:
        if not isinstance(e, dict):
            continue
        e["meeting_id"] = id
        e["message_id"] = message_id
        saved_events.append(ctx.persist_event_row(cur, e, now_utc))
    conn.commit()
    conn.close()

    if ctx.ws_broadcast:
        if saved_tasks:
            await ctx.ws_broadcast({"type": "tasks_confirmed", "data": {"tasks": saved_tasks}, "tasks": saved_tasks})
        if saved_events:
            await ctx.ws_broadcast({"type": "events_confirmed", "data": {"events": saved_events}, "events": saved_events})

    return {"ok": True, "meeting_id": id, "tasks": saved_tasks, "events": saved_events}
