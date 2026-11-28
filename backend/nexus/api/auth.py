from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import events
from ..db import get_db
from ..models import User
from ..security import current_user, hash_password, limiter, make_token, verify_password

r = APIRouter(prefix="/api/auth", tags=["auth"])


class Creds(BaseModel):
    username: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=8, max_length=200)


class PasswordChange(BaseModel):
    current: str
    new: str = Field(min_length=8, max_length=200)


@r.get("/status")
def status(db: Session = Depends(get_db)):
    return {"needs_setup": db.scalar(select(User.id).limit(1)) is None}


@r.post("/setup", dependencies=[Depends(limiter("setup", 5))])
def setup(body: Creds, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).limit(1)):
        raise HTTPException(409, "NEXUS is already set up; sign in instead")
    u = User(username=body.username, password_hash=hash_password(body.password))
    db.add(u)
    db.flush()
    events.log(db, "system.setup", f"Owner account '{u.username}' created", actor="system")
    db.commit()
    return {"token": make_token(u), "user": {"id": u.id, "username": u.username}}


@r.post("/login", dependencies=[Depends(limiter("login", 10))])
def login(body: Creds, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.username == body.username))
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Invalid username or password")
    return {"token": make_token(u), "user": {"id": u.id, "username": u.username}}


@r.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "username": user.username}


@r.post("/password")
def change_password(body: PasswordChange, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(body.new)
    events.log(db, "security.password_changed", "Password changed; all other sessions signed out", actor=user.username)
    db.commit()
    return {"ok": True, "token": make_token(user)}  # old tokens are now invalid; keep this session
