"""SQLAlchemy models."""
from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.sql import func

from db import Base


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Task(Base):
    __tablename__ = "tasks"

    id = Column(String(36), primary_key=True)
    title = Column(String(512), nullable=False)
    description = Column(Text, default="")
    assignee_id = Column(String(36), ForeignKey("users.id"), nullable=True)  # null = unassigned
    due_date = Column(Date, nullable=True)  # YYYY-MM-DD
    status = Column(String(32), default="Not started")
    progress = Column(Integer, default=0)
    source = Column(String(16), default="Manual")
    meeting_id = Column(String(36), nullable=True)
    chat_id = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    subtasks = Column(JSON, default=list)  # [{"id","text","done"}]
    comments = Column(JSON, default=list)  # [{"id","authorId","text","createdAt"}]


class Event(Base):
    __tablename__ = "events"

    id = Column(String(36), primary_key=True)
    type = Column(String(32), nullable=False)  # meeting | task | event
    title = Column(String(512), nullable=False)
    start_at = Column(DateTime(timezone=True), nullable=False)
    end_at = Column(DateTime(timezone=True), nullable=True)
    owner_id = Column(String(36), nullable=True)  # user id or "TEAM" stored as string
    task_id = Column(String(36), ForeignKey("tasks.id"), nullable=True)
    meeting_id = Column(String(36), nullable=True)
