import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from db import get_db
from models import Event
from schemas import EventCreate, EventOut, EventUpdate
import crud

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=dict)
def list_events(
    db: Session = Depends(get_db),
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
):
    q = db.query(Event).order_by(Event.start_at)
    if from_date:
        try:
            from_dt = datetime.fromisoformat(from_date.replace("Z", "+00:00"))
            q = q.filter(Event.start_at >= from_dt)
        except ValueError:
            pass
    if to_date:
        try:
            to_dt = datetime.fromisoformat(to_date.replace("Z", "+00:00"))
            q = q.filter(Event.start_at <= to_dt)
        except ValueError:
            pass
    events = q.all()
    return {"events": [crud.event_to_out(e) for e in events]}


@router.post("", response_model=EventOut)
def create_event(body: EventCreate, db: Session = Depends(get_db)):
    eid = "e_" + uuid.uuid4().hex[:12]
    ev = crud.event_create(db, body, eid)
    return crud.event_to_out(ev)


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: str, db: Session = Depends(get_db)):
    e = db.query(Event).filter(Event.id == event_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Event not found")
    return crud.event_to_out(e)


@router.patch("/{event_id}", response_model=EventOut)
def update_event(event_id: str, body: EventUpdate, db: Session = Depends(get_db)):
    e = db.query(Event).filter(Event.id == event_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Event not found")
    crud.event_update(db, e, body)
    return crud.event_to_out(e)


@router.delete("/{event_id}")
def delete_event(event_id: str, db: Session = Depends(get_db)):
    e = db.query(Event).filter(Event.id == event_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Event not found")
    db.delete(e)
    db.commit()
    return {"ok": True}
