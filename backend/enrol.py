"""Enrolment-lite: a staff member adds a mother. No name, phone, address or photo."""
import secrets
import string
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints

from backend.checkin.mother_session import issue_token
from backend.db import AuditLog, Mother, now
from backend.loop import record_bereavement

ID_LETTERS = string.ascii_uppercase + string.digits


class SncuFacts(BaseModel):
    """Optional facts from the SNCU discharge. The limits are checked here, in one place."""
    model_config = ConfigDict(extra="forbid")
    hospital: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None = None
    sncu_preterm: StrictBool | None = None
    birth_weight_g: Annotated[int, Field(ge=300, le=6000)] | None = None
    sncu_days: Annotated[int, Field(ge=0, le=365)] | None = None
    delivery_type: Literal["vaginal", "caesarean", "assisted"] | None = None
    delivery_complications: StrictBool | None = None
    mother_age: Annotated[int, Field(ge=12, le=60)] | None = None
    baby_outcome: Literal["home", "readmitted", "lost"] | None = None


def low_start_reasons(facts):
    """Which low-start rules match. team rule, not validated, needs clinician review"""
    rules = [
        ("preterm", facts.sncu_preterm is True),
        ("birth weight below 1500 g", facts.birth_weight_g is not None and facts.birth_weight_g < 1500),
        ("7 or more days in SNCU", facts.sncu_days is not None and facts.sncu_days >= 7),
        ("baby readmitted", facts.baby_outcome == "readmitted"),
        ("baby lost", facts.baby_outcome == "lost"),
    ]
    return [name for name, matched in rules if matched]


def new_mother_id(session):
    """A random id like "M-7QK2ZD" that nobody has yet."""
    while True:
        mother_id = "M-" + "".join(secrets.choice(ID_LETTERS) for _ in range(6))
        if session.get(Mother, mother_id) is None:
            return mother_id


def enrol_mother(session, staff_name, discharge_date, low_start, consent_care_team,
                 consent_keep_recordings=False, consent_training_use=False, mother_id=None, **facts):
    """Create the mother and her session token. Returns (mother_id, token).

    low_start=None means: decide from the SNCU facts. True or False always wins.
    """
    facts = SncuFacts(**facts)      # a bad value raises ValueError
    if low_start is None:
        # team rule, not validated, needs clinician review
        low_start = bool(low_start_reasons(facts))
    if consent_care_team is not True:
        raise ValueError("care-team consent is required to enrol")
    # the later of the two, so "today" in India is not refused just after midnight
    if discharge_date > max(date.today(), now().date()):
        raise ValueError("discharge_date cannot be in the future")
    if mother_id is None:
        mother_id = new_mother_id(session)
    elif session.get(Mother, mother_id) is not None:
        raise ValueError("this mother is already enrolled")

    # the consent flags are only recorded; nothing uses the last two yet
    mother = Mother(
        id=mother_id, discharge_date=discharge_date, low_start=low_start,
        consent_care_team=True, consent_keep_recordings=consent_keep_recordings,
        consent_training_use=consent_training_use, consented_at=now(), enrolled_by=staff_name, **facts.model_dump(),
    )
    session.add(mother)
    session.add(AuditLog(who=staff_name, what=f"enrolled mother {mother_id}"))
    if facts.baby_outcome == "lost":
        record_bereavement(session, mother, staff_name)
    token = issue_token(mother_id, session)      # this also saves (commits)
    return mother_id, token
