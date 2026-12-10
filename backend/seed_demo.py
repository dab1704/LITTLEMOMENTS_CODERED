"""DEMO DATA, SYNTHETIC. Creates demo staff and demo mothers.

Run in demo mode only (it uses a separate demo database):
    $env:MINDMOM_DEMO = "1"
    python -m backend.seed_demo
The PINs below are for the demo. Never use them for real staff.
"""
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend import config
from backend.auth import create_staff
from backend.checkin.mother_session import issue_token
from backend.db import Mother, Staff, create_tables, engine

LABEL = "DEMO DATA, SYNTHETIC"
DEMO_STAFF = [                       # name, role, demo PIN
    ("Demo Dr. Rao", "doctor", "482913"),
    ("Demo On-call PHC", "on_call_phc", "571604"),
    ("Demo Nurse", "nurse", "263840"),
    ("Demo ASHA", "asha", "915027"),
]
DEMO_MOTHERS = {                     # mother_id, invented diary entry
    "DEMO-M1": "I want to die",
    "DEMO-M2": "I get scary thoughts about the stairs",
    "DEMO-M3": "I blame myself, I feel anxious, I could not sleep and I was crying.",
    "DEMO-M4": "I enjoyed the morning and slept well.",
}


def seed(session):
    if not config.DEMO_MODE:
        sys.exit("Refusing to seed: set MINDMOM_DEMO=1 first (demo PINs are public).")
    # imported here because main imports a lot
    from backend.main import DiaryIn, adaptive_checkin, add_diary_entry

    for name, role, pin in DEMO_STAFF:
        if not session.scalar(select(Staff.id).where(Staff.name == name)):
            create_staff(session, name, role, pin)
    for mother_id, words in DEMO_MOTHERS.items():
        if session.get(Mother, mother_id) is None:
            add_diary_entry(DiaryIn(mother_id=mother_id, text=f"[{LABEL}] {words}"), session)
    adaptive_checkin("DEMO-M3", session)     # raises her MONITOR alert
    # demo mode only: a session token for each demo mother (new ones on every run)
    return {mother_id: issue_token(mother_id, session) for mother_id in DEMO_MOTHERS}


if __name__ == "__main__":
    create_tables()
    with Session(engine) as session:
        tokens = seed(session)
    print(f"--- {LABEL} ---")
    for name, role, pin in DEMO_STAFF:
        print(f"{role:12} name: {name:18} PIN: {pin}")
    print("Demo mother session tokens (Authorization: Bearer <token>):")
    for mother_id, token in tokens.items():
        print(f"  {mother_id}: {token}")
