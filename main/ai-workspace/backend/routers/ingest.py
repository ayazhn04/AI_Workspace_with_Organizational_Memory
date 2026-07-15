"""POST /ingest/text: extract tasks/events via Ollama and persist."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
from models import User
from schemas import EventCreate, EventOut, IngestTextRequest, IngestTextResponse, TaskCreate, TaskOut
import crud
from services.date_inference import infer_due_date
from services.ollama import extract_from_text

router = APIRouter(prefix="/ingest", tags=["ingest"])


def _ensure_user_by_name(db: Session, name: str) -> str | None:
    """Return user id if we find a user with this name (case-insensitive); else None."""
    if not name or not name.strip():
        return None
    u = db.query(User).filter(User.name.ilike(name.strip())).first()
    return u.id if u else None


@router.post("/text", response_model=IngestTextResponse)
def ingest_text(body: IngestTextRequest, db: Session = Depends(get_db)):
    out = extract_from_text(body.text)
    if out.get("error"):
        raise HTTPException(status_code=422, detail={"message": out["error"], "raw": out.get("raw_model_output")})

    created_tasks: List[TaskOut] = []
    created_events: List[EventOut] = []
    ref = datetime.now(timezone.utc)

    for raw in out.get("tasks") or []:
        if not isinstance(raw, dict) or not raw.get("title"):
            continue
        title = str(raw["title"])[:512]
        due_date = None
        if raw.get("due_date"):
            try:
                due_date = datetime.fromisoformat(str(raw["due_date"]).replace("Z", "+00:00")).date()
            except (ValueError, TypeError):
                pass
        if due_date is None:
            due_date = infer_due_date(f"{raw.get('title', '')}\n{raw.get('description', '')}")
        assignee_name = raw.get("assignee")
        assignee_id = _ensure_user_by_name(db, assignee_name) if assignee_name else None
        tid = "t_" + uuid.uuid4().hex[:12]
        task_create = TaskCreate(
            title=title,
            description=str(raw.get("description") or "")[:2048],
            assigneeId=assignee_id or "TEAM",
            dueDate=due_date,
            status="Not started",
            progress=0,
            source="AI",
        )
        task = crud.task_create(db, task_create, tid)
        created_tasks.append(crud.task_to_out(task))
        if task.due_date:
            eid = "e_" + uuid.uuid4().hex[:12]
            start_at = datetime.combine(task.due_date, datetime.min.time().replace(hour=9, minute=0, second=0)).replace(tzinfo=timezone.utc)
            ev_schema = EventCreate(type="task", title=f"Deadline: {task.title}", startAt=start_at, ownerId=crud.task_assignee_for_api(task.assignee_id), taskId=task.id)
            ev = crud.event_create(db, ev_schema, eid)
            created_events.append(crud.event_to_out(ev))

    for raw in out.get("events") or []:
        if not isinstance(raw, dict) or not raw.get("title"):
            continue
        title = str(raw["title"])[:512]
        start_val = raw.get("start")
        start_at = ref
        if start_val:
            try:
                s = str(start_val)
                if "T" in s:
                    start_at = datetime.fromisoformat(s.replace("Z", "+00:00"))
                else:
                    start_at = datetime.combine(datetime.fromisoformat(s).date(), datetime.min.time().replace(hour=9, minute=0, second=0))
                if start_at.tzinfo is None:
                    start_at = start_at.replace(tzinfo=timezone.utc)
            except (ValueError, TypeError):
                pass
        elif raw.get("title"):
            inferred_day = infer_due_date(str(raw.get("title")))
            if inferred_day:
                start_at = datetime.combine(
                    inferred_day, datetime.min.time().replace(hour=9, minute=0, second=0)
                ).replace(tzinfo=timezone.utc)
        end_at = None
        if raw.get("end"):
            try:
                e = str(raw["end"])
                end_at = datetime.fromisoformat(e.replace("Z", "+00:00"))
                if end_at.tzinfo is None:
                    end_at = end_at.replace(tzinfo=timezone.utc)
            except (ValueError, TypeError):
                pass
        eid = "e_" + uuid.uuid4().hex[:12]
        ev_schema = EventCreate(type="event", title=title, startAt=start_at, endAt=end_at, ownerId="TEAM")
        ev = crud.event_create(db, ev_schema, eid)
        created_events.append(crud.event_to_out(ev))

    return IngestTextResponse(tasks=created_tasks, events=created_events, raw_model_output=out.get("raw_model_output"))
