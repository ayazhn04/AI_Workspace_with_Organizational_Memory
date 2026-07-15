"""CRUD helpers: convert DB models to API shapes and vice versa."""
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from models import Event, Task, User
from schemas import EventCreate, EventOut, EventUpdate, TaskCreate, TaskOut, TaskUpdate, UserCreate, UserOut


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.isoformat().replace("+00:00", "Z") if dt.tzinfo else dt.isoformat() + "Z"


def _date_str(d: Optional[date]) -> Optional[str]:
    if d is None:
        return None
    return d.isoformat()


# ----- Users -----
def user_to_out(u: User) -> UserOut:
    return UserOut(id=u.id, name=u.name, email=u.email)


def user_create(db: Session, s: UserCreate, id: str) -> User:
    u = User(id=id, name=s.name, email=s.email)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


# ----- Tasks -----
def task_assignee_for_api(assignee_id: Optional[str]) -> str:
    """Frontend expects assigneeId: string or 'TEAM'. Map null to 'TEAM' for compatibility."""
    return assignee_id if assignee_id else "TEAM"


def task_to_out(t: Task) -> TaskOut:
    return TaskOut(
        id=t.id,
        title=t.title,
        description=t.description or "",
        assigneeId=task_assignee_for_api(t.assignee_id),
        dueDate=_date_str(t.due_date),
        status=t.status or "Not started",
        progress=t.progress or 0,
        source=t.source or "Manual",
        meetingId=t.meeting_id,
        chatId=t.chat_id,
        createdAt=_iso(t.created_at) or "",
        subtasks=t.subtasks if isinstance(t.subtasks, list) else [],
        comments=t.comments if isinstance(t.comments, list) else [],
    )


def task_create(db: Session, s: TaskCreate, id: str) -> Task:
    assignee = s.assigneeId if s.assigneeId and s.assigneeId != "TEAM" else None
    subtasks = [x.model_dump() for x in s.subtasks] if s.subtasks else []
    comments = [x.model_dump() for x in s.comments] if s.comments else []
    t = Task(
        id=id,
        title=s.title,
        description=s.description or "",
        assignee_id=assignee,
        due_date=s.dueDate,
        status=s.status,
        progress=s.progress,
        source=s.source,
        meeting_id=s.meetingId,
        chat_id=s.chatId,
        subtasks=subtasks,
        comments=comments,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


def task_update(db: Session, t: Task, s: TaskUpdate) -> Task:
    if s.title is not None:
        t.title = s.title
    if s.description is not None:
        t.description = s.description
    if s.assigneeId is not None:
        t.assignee_id = s.assigneeId if s.assigneeId != "TEAM" else None
    if s.dueDate is not None:
        t.due_date = s.dueDate
    if s.status is not None:
        t.status = s.status
    if s.progress is not None:
        t.progress = s.progress
    if s.source is not None:
        t.source = s.source
    if s.meetingId is not None:
        t.meeting_id = s.meetingId
    if s.chatId is not None:
        t.chat_id = s.chatId
    if s.subtasks is not None:
        t.subtasks = [x.model_dump() for x in s.subtasks]
    if s.comments is not None:
        t.comments = [x.model_dump() for x in s.comments]
    db.commit()
    db.refresh(t)
    return t


# ----- Events -----
def event_to_out(e: Event) -> EventOut:
    return EventOut(
        id=e.id,
        type=e.type,
        title=e.title,
        startAt=_iso(e.start_at) or "",
        endAt=_iso(e.end_at),
        ownerId=e.owner_id,
        taskId=e.task_id,
        meetingId=e.meeting_id,
    )


def event_create(db: Session, s: EventCreate, id: str) -> Event:
    ev = Event(
        id=id,
        type=s.type,
        title=s.title,
        start_at=s.startAt,
        end_at=s.endAt,
        owner_id=s.ownerId,
        task_id=s.taskId,
        meeting_id=s.meetingId,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


def event_update(db: Session, e: Event, s: EventUpdate) -> Event:
    if s.type is not None:
        e.type = s.type
    if s.title is not None:
        e.title = s.title
    if s.startAt is not None:
        e.start_at = s.startAt
    if s.endAt is not None:
        e.end_at = s.endAt
    if s.ownerId is not None:
        e.owner_id = s.ownerId
    if s.taskId is not None:
        e.task_id = s.taskId
    if s.meetingId is not None:
        e.meeting_id = s.meetingId
    db.commit()
    db.refresh(e)
    return e
