"""The SNCU side: link codes, the nurse's cohort list, baby outcome and counts.

Nothing here closes, dismisses or lowers an alert. Nothing sends an SMS.
The rules about low start and bereavement are team rules, not validated,
and need clinician review.
"""
import secrets
from datetime import timedelta
from statistics import median
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend import config
from backend.auth import current_staff, require_role
from backend.checkin.mother_session import fingerprint, issue_token
from backend.checkin.schedule import SILENT_DAYS, should_ask_epds
from backend.db import Alert, AuditLog, EpdsResult, LinkCode, Mother, get_session, now
from backend.enrol import low_start_reasons
from backend.loop import CLOSED, days_silent, record_bereavement, stamp
from backend.postpartum import days_postpartum

router = APIRouter()
LINK_LETTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"     # no 0 O 1 I L
LINK_DAYS = 7
BAD_CODE = "That code is not valid. Ask your care team for a new one."
LEVEL_RANK = {"EMERGENCY": 3, "REFER": 2, "MONITOR": 1}
CARE_ROLES = require_role("nurse", "asha", "doctor")
wrong_tries = {}      # IP address -> times of wrong codes (forgotten on restart)


def create_link_code(session, mother_id, staff_name):
    """A new 8 character code. Only its hash is stored, so it is shown once."""
    code = "".join(secrets.choice(LINK_LETTERS) for _ in range(8))
    session.add(LinkCode(code_hash=fingerprint(code), mother_id=mother_id,
                         expires_at=now() + timedelta(days=LINK_DAYS)))
    session.add(AuditLog(who=staff_name, what=f"enrol-link: issued a link code for mother {mother_id}"))
    session.commit()
    return code


class LinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    link_code: str = Field(max_length=20)


@router.post("/mother/link")
def link_mother(body: LinkIn, request: Request, session: Session = Depends(get_session)):
    """Swap a link code for her session token. Her PIN stays on her phone."""
    address = request.client.host if request.client else "unknown"
    since = now() - timedelta(minutes=config.LOCK_MINUTES)
    recent = [when for when in wrong_tries.get(address, []) if when > since]
    if len(recent) >= config.MAX_PIN_ATTEMPTS:
        raise HTTPException(429, "Too many wrong codes. Try again in a few minutes.")

    code_hash = fingerprint(body.link_code.strip().upper())
    # one statement, so two phones cannot both use the same code
    done = session.execute(update(LinkCode).where(
        LinkCode.code_hash == code_hash, LinkCode.used_at.is_(None), LinkCode.expires_at > now(),
    ).values(used_at=now()))
    if done.rowcount == 0:
        wrong_tries[address] = recent + [now()]
        raise HTTPException(400, BAD_CODE)      # the same for wrong, used and expired

    mother_id = session.get(LinkCode, code_hash).mother_id
    session.add(AuditLog(who=f"mother {mother_id}", what="link-used"))
    return {"mother_id": mother_id, "token": issue_token(mother_id, session)}


# --- demo-only login shortcut (only when MINDMOM_DEMO=1; never enable in a real deployment) ---

DEMO_ACCOUNTS = {          # the mothers made by seed_demo.py, with friendly labels
    "DEMO-DAY1": "Day 1", "DEMO-DAY7": "Day 7", "DEMO-DAY14": "Day 14", "DEMO-DAY40": "Day 40",
    "DEMO-LOWSTART": "Low start", "DEMO-SILENT": "Silent", "DEMO-VOICE": "Voice",
    "DEMO-READMIT": "Readmitted", "DEMO-REAL": "Day 40 story",
}


def hide_unless_demo():
    """Without MINDMOM_DEMO=1 these routes answer 404, exactly like a route that does not exist."""
    if not config.demo_mode():
        raise HTTPException(404, "Not Found")


class DemoLoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(max_length=40)


@router.get("/demo/accounts")
def demo_accounts(session: Session = Depends(get_session)):
    """The demo mothers that exist. Ids and labels only, never a token."""
    hide_unless_demo()
    ids = set(session.scalars(select(Mother.id).where(Mother.id.in_(DEMO_ACCOUNTS))).all())
    return [{"id": i, "label": label} for i, label in DEMO_ACCOUNTS.items() if i in ids]


@router.post("/demo/login")
def demo_login(body: DemoLoginIn, request: Request, session: Session = Depends(get_session)):
    """A normal mother token for a seeded demo mother. Same shape as POST /mother/link."""
    hide_unless_demo()
    address = request.client.host if request.client else "unknown"
    since = now() - timedelta(minutes=config.LOCK_MINUTES)
    recent = [when for when in wrong_tries.get(address, []) if when > since]
    if len(recent) >= config.MAX_PIN_ATTEMPTS:        # same limit as /mother/link
        raise HTTPException(429, "Too many wrong codes. Try again in a few minutes.")

    # only the fixed demo list works, so a real mother can never get a token here
    if body.id not in DEMO_ACCOUNTS or session.get(Mother, body.id) is None:
        wrong_tries[address] = recent + [now()]
        raise HTTPException(404, "Not Found")
    session.add(AuditLog(who=f"mother {body.id}", what="demo-login"))
    return {"mother_id": body.id, "token": issue_token(body.id, session)}


# --- what staff see ---

def cohort(session):
    """Every enrolled mother. Staff have no hospital yet, so nothing is filtered by it."""
    return session.scalars(select(Mother).where(Mother.enrolled_by.is_not(None))).all()


def linked_ids(session):
    return set(session.scalars(select(LinkCode.mother_id).where(LinkCode.used_at.is_not(None))))


def open_alert_level(session, mother_id):
    """The highest level among her alerts that are not closed, or None."""
    levels = session.scalars(select(Alert.level).where(
        Alert.mother_id == mother_id, Alert.status.not_in(CLOSED))).all()
    return max(levels, key=lambda level: LEVEL_RANK.get(level, 0), default=None)


def cohort_row(session, mother, linked):
    last, silent = days_silent(session, mother, now().date())
    return {
        **({"first_name": mother.first_name} if mother.first_name else {}),     # only if she chose to show it
        "mother_id": mother.id,
        "days_postpartum": days_postpartum(mother),
        "low_start": mother.low_start,
        "low_start_reasons": low_start_reasons(mother),
        "hospital": mother.hospital,
        "baby_outcome": mother.baby_outcome,
        "last_diary_at": stamp(last),
        "days_silent": silent,
        "open_alert_level": open_alert_level(session, mother.id),
        "epds_due": should_ask_epds(mother.id, session=session),
        "linked": mother.id in linked,
    }


@router.get("/staff/sncu/mothers", dependencies=[Depends(current_staff)])
def sncu_mothers(session: Session = Depends(get_session)):
    linked = linked_ids(session)
    rows = [cohort_row(session, mother, linked) for mother in cohort(session)]
    # highest open alert first, then longest silent
    return sorted(rows, key=lambda r: (-LEVEL_RANK.get(r["open_alert_level"], 0), -r["days_silent"],
                                       r["mother_id"]))


@router.get("/staff/sncu/summary", dependencies=[Depends(CARE_ROLES)])
def sncu_summary(session: Session = Depends(get_session)):
    """Counts only, about enrolled mothers. No ids."""
    mothers = cohort(session)
    ids = [mother.id for mother in mothers]
    alerts = session.scalars(select(Alert).where(Alert.mother_id.in_(ids))).all()
    results = session.scalars(select(EpdsResult.id).where(
        EpdsResult.mother_id.in_(ids), EpdsResult.created_at > now() - timedelta(days=14))).all()
    waits = [(a.acknowledged_at - a.created_at).total_seconds() / 3600 for a in alerts if a.acknowledged_at]
    today = now().date()
    return {
        "enrolled": len(mothers),
        "linked": len(linked_ids(session) & set(ids)),
        "low_start": sum(mother.low_start for mother in mothers),
        "epds_completed_14_days": len(results),
        "open_alerts": {level: sum(a.level == level and a.status not in CLOSED for a in alerts)
                        for level in LEVEL_RANK},
        "alerts_closed_with_outcome": sum(a.status == "outcome" for a in alerts),
        "median_hours_to_acknowledge": round(median(waits), 1) if waits else None,
        "mothers_silent_3_plus_days": sum(
            days_silent(session, mother, today)[1] >= SILENT_DAYS for mother in mothers),
        "generated_at": stamp(now()),
    }


# --- baby outcome ---

class OutcomeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    baby_outcome: Literal["home", "readmitted", "lost"]


@router.patch("/staff/mother/{mother_id}/baby-outcome")
def set_baby_outcome(mother_id: str, body: OutcomeIn, staff=Depends(CARE_ROLES),
                     session: Session = Depends(get_session)):
    mother = session.get(Mother, mother_id)
    if mother is None:
        raise HTTPException(404, "Mother not found")
    old, new = mother.baby_outcome, body.baby_outcome
    mother.baby_outcome = new
    session.add(AuditLog(who=staff.name, what=f"baby outcome of mother {mother_id}: {old} -> {new}"))

    # team rules, not validated, need clinician review
    if new == "readmitted":
        mother.low_start = True      # the EPDS schedule reads this
    if new == "lost":
        record_bereavement(session, mother, staff.name)
    session.commit()
    return {"mother_id": mother_id, "baby_outcome": new, "low_start": mother.low_start,
            "low_start_reasons": low_start_reasons(mother), "bereavement": mother.bereavement}
