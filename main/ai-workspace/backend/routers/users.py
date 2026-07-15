import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
from models import User
from schemas import UserCreate, UserOut
import crud

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=dict)
def list_users(db: Session = Depends(get_db)):
    users = db.query(User).all()
    return {"users": [crud.user_to_out(u) for u in users]}


@router.post("", response_model=UserOut)
def create_user(body: UserCreate, db: Session = Depends(get_db)):
    uid = "u_" + uuid.uuid4().hex[:8]
    user = crud.user_create(db, body, uid)
    return crud.user_to_out(user)
