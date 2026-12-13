"""Community mothers: self sign-up and the clinic directory.

A community mother signed up by herself, with no nurse. Nobody on staff can contact her,
so she gets NO alert in the staff queue and the app never says staff were told.
Sign-up collects no names, phone numbers or other personal data. Later, a mother may choose to show her
FIRST name on her record (PUT /mother/first-name below): her own choice, one field, easy to clear.
"""
import logging
import unicodedata
from datetime import timedelta
from pathlib import Path
from typing import Annotated, Literal

import yaml
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend import config
from backend.checkin.form import LANGUAGES
from backend.checkin.mother_session import current_mother, issue_token
from backend.auth import current_staff, require_role
from backend.db import (COMMUNITY, Alert, AuditLog, DiaryEntry, EpdsResult, Mother, TalkListen, VoiceMeasure, get_session,
                        now)
from backend.postpartum import days_postpartum
from backend.safety.rules import combine
from backend.talk_topics import talk_topics
from backend.enrol import new_mother_id

log = logging.getLogger(__name__)
router = APIRouter()

CLINICS_FILE = Path(__file__).parent / "data" / "clinics.yaml"
KINDS = ("PHC", "hospital", "counselling")
FIELDS = ("name", "area", "district", "phone", "hours", "kind", "verified")
CLINIC_HITS_PER_MINUTE = 30
new_tries = {}      # IP address -> times of sign-ups (forgotten on restart)
clinic_hits = {}    # IP address -> times of directory requests (forgotten on restart)


def too_many(table, address, limit, minutes):
    """Record one request from this address; True if it is over the limit."""
    since = now() - timedelta(minutes=minutes)
    recent = [when for when in table.get(address, []) if when > since]
    table[address] = recent + [now()]
    return len(recent) >= limit


def address_of(request):
    return request.client.host if request.client else "unknown"


def is_community(session, mother_id):
    mother = session.get(Mother, mother_id)
    return mother is not None and mother.cohort == COMMUNITY


def community_fields(session, mother_id, level):
    """Extra check-in response fields for a community mother. Empty for everyone else."""
    if not is_community(session, mother_id):
        return {}
    extra = {"notified_staff": False}       # nobody on staff is told, and we never say so
    if level in ("REFER", "EMERGENCY"):
        extra["suggested_care"] = {"kind": "clinic_list", "tier": level}
    return extra


# --- self sign-up ---

class SelfEnrolIn(BaseModel):
    model_config = ConfigDict(extra="forbid")      # no names, phone numbers or anything else
    days_postpartum: Annotated[StrictInt, Field(ge=0, le=365)]
    language: Literal[LANGUAGES]


@router.post("/mother/self-enrol")
def self_enrol(body: SelfEnrolIn, request: Request, session: Session = Depends(get_session)):
    """Make a community mother and give her a normal session token."""
    if too_many(new_tries, address_of(request), config.MAX_PIN_ATTEMPTS, config.LOCK_MINUTES):
        raise HTTPException(429, "Too many sign-ups. Try again in a few minutes.")
    mother_id = new_mother_id(session)
    # day 0 of the EPDS schedule, worked out from "days since the birth"
    session.add(Mother(id=mother_id, cohort=COMMUNITY, discharge_date=now().date() - timedelta(days=body.days_postpartum)))
    session.add(AuditLog(who="system", what=f"community mother {mother_id} signed up (language {body.language})"))
    return {"mother_id": mother_id, "token": issue_token(mother_id, session), "language": body.language}


# --- welcome questions (context only: nothing here decides a safety level) ---

class WelcomeContextIn(BaseModel):
    model_config = ConfigDict(extra="forbid")      # tap choices only, no free text
    home_help: Literal["partner", "family", "friends", "alone"] | None = None
    sleep_last_night: Literal["well", "some", "little"] | None = None
    # "getting to know you": tap choices. "Prefer not to say" is simply not sent. Her name is never sent.
    age_band: Literal["under_18", "18_24", "25_29", "30_34", "35_plus"] | None = None
    first_baby: Literal["yes", "no"] | None = None
    baby_location: Literal["home", "hospital", "sncu"] | None = None


@router.post("/mother/welcome-context")
def welcome_context(body: WelcomeContextIn, mother_id: str = Depends(current_mother),
                    session: Session = Depends(get_session)):
    """Save her two optional welcome answers. Her own token decides who she is."""
    mother = session.get(Mother, mother_id)
    # only the answers that were sent are written, so a later call never wipes an earlier one
    for field in body.model_fields_set:
        setattr(mother, field, getattr(body, field))
    session.commit()
    return {"saved": True}


# --- her first name (only if she chooses to show it) ---

FIRST_NAME_MAX = 30


class FirstNameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    first_name: str | None = None          # None or empty clears it

    @field_validator("first_name")
    @classmethod
    def letters_only(cls, value):
        """Up to 30 characters: letters, spaces and hyphens. No digits, emails, phone numbers or symbols."""
        value = (value or "").strip()
        if not value:
            return None
        # letters of any script (the "M" marks are the vowel signs Kannada and Hindi letters need), spaces, hyphens
        letter = lambda ch: ch.isalpha() or unicodedata.category(ch).startswith("M")
        if len(value) > FIRST_NAME_MAX or not any(ch.isalpha() for ch in value) \
                or not all(letter(ch) or ch in " -" for ch in value):
            raise ValueError("a first name is letters, spaces and hyphens only, up to 30 characters")
        return value


@router.get("/mother/first-name")
def get_first_name(mother_id: str = Depends(current_mother), session: Session = Depends(get_session)):
    """Her own saved first name (or None), so it is still there after she logs in again."""
    return {"first_name": session.get(Mother, mother_id).first_name}


@router.put("/mother/first-name")
def set_first_name(body: FirstNameIn, mother_id: str = Depends(current_mother),
                   session: Session = Depends(get_session)):
    """Set or clear ONLY her own first name: her token decides who she is, never a field she sends.

    The audit log says only "first name set" or "first name cleared": the name itself is never logged.
    """
    mother = session.get(Mother, mother_id)
    mother.first_name = body.first_name
    session.add(AuditLog(who=mother_id, what="first name set" if body.first_name else "first name cleared"))
    session.commit()
    return {"first_name": mother.first_name}


# --- staff: the Self-joined tab ---

RECENT_DAYS = 14


def recent_level(session, mother_id, when):
    """The highest level among her last 14 days of diary entries, check-ins and spoken-word results.

    For display only. No alert is made for a self-joined mother, and this changes nothing.
    """
    since = when - timedelta(days=RECENT_DAYS)
    levels = [*session.scalars(select(DiaryEntry.level).where(DiaryEntry.mother_id == mother_id, DiaryEntry.created_at > since)),
              *session.scalars(select(EpdsResult.level).where(EpdsResult.mother_id == mother_id, EpdsResult.created_at > since)),
              *session.scalars(select(TalkListen.gate_level).where(TalkListen.mother_id == mother_id,
                                                                   TalkListen.created_at > since, TalkListen.gate_level.is_not(None)))]
    return combine(levels)


def latest_activity(session, mother_id):
    """The date of her newest diary entry, check-in, voice clip or Talk clip, or None."""
    newest = [session.scalar(select(func.max(column)).where(owner == mother_id)) for column, owner in (
        (DiaryEntry.created_at, DiaryEntry.mother_id), (EpdsResult.created_at, EpdsResult.mother_id),
        (VoiceMeasure.recorded_at, VoiceMeasure.mother_id), (TalkListen.created_at, TalkListen.mother_id))]
    newest = [moment for moment in newest if moment is not None]
    return max(newest).date().isoformat() if newest else None


def self_joined_row(session, mother, when):
    row = {"mother_id": mother.id, "self_joined": True, "level": recent_level(session, mother.id, when),
           "latest_activity": latest_activity(session, mother.id), "days_postpartum": days_postpartum(mother, when.date()),
           "talk_topics": talk_topics(session, mother.id, when)}
    if mother.first_name:      # only if she chose to show it
        row["first_name"] = mother.first_name
    return row


@router.get("/staff/community/mothers", dependencies=[Depends(current_staff)])
def self_joined_mothers(session: Session = Depends(get_session)):
    """Every self-joined mother, newest activity first. Counts and labels only: no words, no audio."""
    when = now()
    mothers = session.scalars(select(Mother).where(Mother.cohort == COMMUNITY)).all()
    rows = [self_joined_row(session, mother, when) for mother in mothers]
    return sorted(rows, key=lambda row: (row["latest_activity"] or "", row["mother_id"]), reverse=True)


@router.get("/staff/community/mothers/{mother_id}", dependencies=[Depends(current_staff)])
def self_joined_detail(mother_id: str, session: Session = Depends(get_session)):
    """One self-joined mother: the row, her alerts (there are none by design) and her questionnaire results."""
    mother = session.get(Mother, mother_id)
    if mother is None or mother.cohort != COMMUNITY:
        raise HTTPException(404, "Mother not found")
    alerts = session.scalars(select(Alert).where(Alert.mother_id == mother_id).order_by(Alert.id.desc())).all()
    results = session.scalars(select(EpdsResult).where(EpdsResult.mother_id == mother_id)
                              .order_by(EpdsResult.created_at.desc())).all()
    return {**self_joined_row(session, mother, now()),
            "alerts": [{"id": a.id, "level": a.level, "status": a.status, "created_at": a.created_at.isoformat() + "Z"} for a in alerts],
            "questionnaires": [{"created_at": r.created_at.isoformat() + "Z", "total": r.total,
                                "item10_points": r.item10_points, "level": r.level} for r in results]}


@router.get("/staff/community/summary", dependencies=[Depends(require_role("nurse", "asha", "doctor"))])
def community_summary(session: Session = Depends(get_session)):
    """One anonymous number. These mothers have no alerts and nobody can contact them."""
    count = session.scalar(select(func.count()).select_from(Mother).where(Mother.cohort == COMMUNITY))
    return {"community_self_enrolled": count}


# --- clinic directory ---

def load_clinics():
    """Read backend/data/clinics.yaml and check every entry."""
    clinics = yaml.safe_load(CLINICS_FILE.read_text(encoding="utf-8"))["clinics"]
    for row in clinics:
        if set(row) != set(FIELDS) or row["kind"] not in KINDS or not isinstance(row["verified"], bool):
            raise ValueError(f"bad clinic entry in {CLINICS_FILE.name}: {row.get('name')!r}")
    return clinics


@router.get("/clinics")
def clinics(request: Request, district: str | None = None, mother_id: str = Depends(current_mother)):
    """Clinics a community mother can go to. Needs any valid mother token."""
    if too_many(clinic_hits, address_of(request), CLINIC_HITS_PER_MINUTE, 1):
        raise HTTPException(429, "Too many requests. Please wait a minute.")
    try:
        rows = load_clinics()
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError):
        log.exception("clinic directory could not be read")
        raise HTTPException(500, "The clinic list is not available right now.")
    if district:
        rows = [row for row in rows if row["district"].casefold() == district.strip().casefold()]
    return rows
