"""Enrolment-lite: a staff member adds a mother. No name, phone, address or photo."""
import secrets
import string
from datetime import date

from backend.checkin.mother_session import issue_token
from backend.db import AuditLog, Mother, now

ID_LETTERS = string.ascii_uppercase + string.digits


def new_mother_id(session):
    """A random id like "M-7QK2ZD" that nobody has yet."""
    while True:
        mother_id = "M-" + "".join(secrets.choice(ID_LETTERS) for _ in range(6))
        if session.get(Mother, mother_id) is None:
            return mother_id


def enrol_mother(session, staff_name, discharge_date, low_start, consent_care_team,
                 consent_keep_recordings=False, consent_training_use=False, mother_id=None):
    """Create the mother and her session token. Returns (mother_id, token)."""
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
    session.add(Mother(
        id=mother_id, discharge_date=discharge_date, low_start=low_start,
        consent_care_team=True, consent_keep_recordings=consent_keep_recordings,
        consent_training_use=consent_training_use, consented_at=now(), enrolled_by=staff_name,
    ))
    session.add(AuditLog(who=staff_name, what=f"enrolled mother {mother_id}"))
    token = issue_token(mother_id, session)      # this also saves (commits)
    return mother_id, token
