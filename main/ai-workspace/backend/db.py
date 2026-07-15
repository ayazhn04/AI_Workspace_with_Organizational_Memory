"""Database engine and session."""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables and seed default users if empty."""
    from models import Event, Task, User  # noqa: F401

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            for name, uid in [("Aya", "u_aya"), ("Zhansulu", "u_zhansulu"), ("Aigerim", "u_aigerim")]:
                db.add(User(id=uid, name=name, email=None))
            db.commit()
    finally:
        db.close()
