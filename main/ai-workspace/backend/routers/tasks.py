import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
from models import Event, Task
from schemas import EventCreate, TaskCreate, TaskOut, TaskUpdate
import crud
from services.date_inference import infer_due_date

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _task_deadline_event_create(db, task: Task, eid: str) -> None:
    start_at = datetime.combine(task.due_date, datetime.min.time().replace(hour=9, minute=0, second=0))
    start_at = start_at.replace(tzinfo=timezone.utc)
    ev_schema = EventCreate(
        type="task",
        title=f"Deadline: {task.title}",
        startAt=start_at,
        ownerId=crud.task_assignee_for_api(task.assignee_id),
        taskId=task.id,
    )
    crud.event_create(db, ev_schema, eid)


@router.get("", response_model=dict)
def list_tasks(db: Session = Depends(get_db)):
    tasks = db.query(Task).order_by(Task.created_at.desc()).all()
    return {"tasks": [crud.task_to_out(t) for t in tasks]}


@router.post("", response_model=TaskOut)
def create_task(body: TaskCreate, db: Session = Depends(get_db)):
    if body.dueDate is None:
        body.dueDate = infer_due_date(f"{body.title}\n{body.description or ''}")
    tid = "t_" + uuid.uuid4().hex[:12]
    task = crud.task_create(db, body, tid)
    if task.due_date:
        eid = "e_" + uuid.uuid4().hex[:12]
        _task_deadline_event_create(db, task, eid)
    return crud.task_to_out(task)


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: str, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    return crud.task_to_out(t)


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(task_id: str, body: TaskUpdate, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    if body.dueDate is None and (body.title is not None or body.description is not None):
        merged_text = f"{body.title or ''}\n{body.description or ''}"
        inferred = infer_due_date(merged_text)
        if inferred:
            body.dueDate = inferred
    crud.task_update(db, t, body)
    if body.dueDate is not None:
        db.query(Event).filter(Event.task_id == task_id).delete()
        db.commit()
        db.refresh(t)
        if t.due_date:
            eid = "e_" + uuid.uuid4().hex[:12]
            _task_deadline_event_create(db, t, eid)
    return crud.task_to_out(t)


@router.delete("/{task_id}")
def delete_task(task_id: str, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    db.query(Event).filter(Event.task_id == task_id).delete()
    db.delete(t)
    db.commit()
    return {"ok": True}
