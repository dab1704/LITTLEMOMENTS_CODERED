"""Shared test helper: log in a staff member without going through the PIN screen."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import create_staff, issue_staff_token
from backend.db import Staff

TEST_PIN = "135790"   # TEST ONLY


def staff_headers(engine, role="doctor", name="Dr. Rao"):
    with Session(engine) as session:
        staff = session.scalar(select(Staff).where(Staff.name == name))
        staff = staff or create_staff(session, name, role, TEST_PIN)
        return {"Authorization": f"Bearer {issue_staff_token(staff, session)}"}
