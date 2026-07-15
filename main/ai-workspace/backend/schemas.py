"""Pydantic schemas for API request/response."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field


# ----- Users -----
class UserBase(BaseModel):
    name: str
    email: Optional[str] = None


class UserCreate(UserBase):
    pass


class UserOut(BaseModel):
    id: str
    name: str
    email: Optional[str] = None

    class Config:
        from_attributes = True


# ----- Tasks (match frontend Task shape) -----
TaskStatus = Literal["Not started", "In progress", "Blocked", "Done"]
TaskSource = Literal["AI", "Manual"]


class SubtaskSchema(BaseModel):
    id: str
    text: str
    done: bool = False


class TaskCommentSchema(BaseModel):
    id: str
    authorId: str  # user id or "AI"
    text: str
    createdAt: str  # ISO datetime


class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = ""
    assigneeId: Optional[str] = None  # user id or "TEAM"; null = unassigned
    dueDate: Optional[date] = None
    status: TaskStatus = "Not started"
    progress: int = Field(0, ge=0, le=100)
    source: TaskSource = "Manual"
    meetingId: Optional[str] = None
    chatId: Optional[str] = None
    subtasks: List[SubtaskSchema] = []
    comments: List[TaskCommentSchema] = []


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    assigneeId: Optional[str] = None
    dueDate: Optional[date] = None
    status: Optional[TaskStatus] = None
    progress: Optional[int] = Field(None, ge=0, le=100)
    source: Optional[TaskSource] = None
    meetingId: Optional[str] = None
    chatId: Optional[str] = None
    subtasks: Optional[List[SubtaskSchema]] = None
    comments: Optional[List[TaskCommentSchema]] = None


class TaskOut(BaseModel):
    id: str
    title: str
    description: str = ""
    assigneeId: str | Literal["TEAM"]  # user id or "TEAM"
    dueDate: Optional[str] = None  # "YYYY-MM-DD"
    status: TaskStatus
    progress: int
    source: TaskSource
    meetingId: Optional[str] = None
    chatId: Optional[str] = None
    createdAt: str  # ISO datetime
    subtasks: List[dict] = []
    comments: List[dict] = []

    class Config:
        from_attributes = True


# ----- Events (match frontend CalendarEvent) -----
EventType = Literal["meeting", "task", "event"]


class EventCreate(BaseModel):
    type: EventType
    title: str
    startAt: datetime
    endAt: Optional[datetime] = None
    ownerId: Optional[str] = None
    taskId: Optional[str] = None
    meetingId: Optional[str] = None


class EventUpdate(BaseModel):
    type: Optional[EventType] = None
    title: Optional[str] = None
    startAt: Optional[datetime] = None
    endAt: Optional[datetime] = None
    ownerId: Optional[str] = None
    taskId: Optional[str] = None
    meetingId: Optional[str] = None


class EventOut(BaseModel):
    id: str
    type: EventType
    title: str
    startAt: str  # ISO
    endAt: Optional[str] = None
    ownerId: Optional[str] = None
    taskId: Optional[str] = None
    meetingId: Optional[str] = None

    class Config:
        from_attributes = True


# ----- Ingest -----
class IngestTextRequest(BaseModel):
    text: str
    source: Optional[Literal["chat", "meeting_report", "notes"]] = "notes"


class IngestTextResponse(BaseModel):
    tasks: List[TaskOut] = []
    events: List[EventOut] = []
    raw_model_output: Optional[dict] = None
