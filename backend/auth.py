"""Staff login with a PIN. The token says who is acting."""
import hashlib
import secrets
from datetime import timedelta

import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session
from typing import Annotated

from backend import config
from backend.db import AuditLog, Staff, StaffSession, get_session, now

ROLES = ("nurse", "doctor", "asha", "on_call_phc")
bearer = HTTPBearer(auto_error=False)
router = APIRouter()
# used when the name is unknown, so that takes as long as a wrong PIN
DUMMY_HASH = bcrypt.hashpw(b"no such staff", bcrypt.gensalt()).decode()


class LoginIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    pin: Annotated[str, StringConstraints(min_length=4, max_length=12)]


def fingerprint(token):
    """Only this hash of a token is stored."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_staff(session, name, role, pin):
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}")
    pin_hash = bcrypt.hashpw(pin.encode("utf-8"), bcrypt.gensalt()).decode()
    staff = Staff(name=name, role=role, pin_hash=pin_hash)
    session.add(staff)
    session.commit()
    return staff


def issue_staff_token(staff, session):
    token = secrets.token_urlsafe(32)
    session.add(StaffSession(token_hash=fingerprint(token), staff_id=staff.id))
    session.commit()
    return token


@router.post("/staff/login")
def login(body: LoginIn, session: Session = Depends(get_session)):
    staff = session.scalar(select(Staff).where(Staff.name == body.name))
    if staff and staff.locked_until and staff.locked_until > now():
        raise HTTPException(429, "Too many wrong PINs. Try again in a few minutes.")
    stored = staff.pin_hash if staff else DUMMY_HASH
    correct = bcrypt.checkpw(body.pin.encode("utf-8")[:72], stored.encode()) and staff is not None
    if not correct:
        if staff:
            staff.failed_logins += 1
            if staff.failed_logins >= config.MAX_PIN_ATTEMPTS:
                staff.failed_logins = 0
                staff.locked_until = now() + timedelta(minutes=config.LOCK_MINUTES)
                session.add(AuditLog(who="system", what=f"locked login for staff {staff.id}"))
            session.commit()
        raise HTTPException(401, "Wrong name or PIN")
    staff.failed_logins = 0
    session.add(AuditLog(who=staff.name, what="logged in"))
    token = issue_staff_token(staff, session)
    return {"token": token, "name": staff.name, "role": staff.role}


def current_staff(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
):
    """The staff member behind the "Authorization: Bearer <token>" header."""
    found = credentials and session.get(StaffSession, fingerprint(credentials.credentials))
    if not found or now() - found.created_at > timedelta(hours=config.SESSION_HOURS):
        raise HTTPException(401, "Staff login required", {"WWW-Authenticate": "Bearer"})
    return session.get(Staff, found.staff_id)


def require_role(*roles):
    """Use as Depends(require_role("doctor")) to allow only these roles."""
    def check(staff: Staff = Depends(current_staff)):
        if staff.role not in roles:
            raise HTTPException(403, f"Only {' or '.join(roles)} may do this")
        return staff
    return check
