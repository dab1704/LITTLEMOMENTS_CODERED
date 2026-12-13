"""When should she be asked the EPDS?"""
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.checkin.adaptive import tracking_score
from backend.db import DiaryEntry, EpdsResult, Mother, engine, now
from backend.voice_view import voice_decision

TRACKING_SCORE_DUE = 4
SILENT_DAYS = 3
REPEAT_AFTER_DAYS = 7   # a trigger does not ask again sooner than this


def answer(due, reason):
    return {"due": due, "reason": reason}


def next_check_in(mother_id, session):
    """The date (YYYY-MM-DD) of her next scheduled questionnaire, or None when none is left on the schedule.

    Read only. It only tells her WHEN, so the mother's screen can say "Next check-in: ...".
    """
    mother = session.get(Mother, mother_id)
    if mother is None:
        return None
    start = mother.discharge_date or mother.created_at.date()
    day = (now().date() - start).days
    upcoming = [m for m in [42, 14] + ([7] if mother.low_start else []) if m > day]
    return (start + timedelta(days=min(upcoming))).isoformat() if upcoming else None


def should_ask_epds(mother_id, session=None):
    """Return {"due": bool, "reason": str}."""
    if session is None:
        with Session(engine) as new_session:
            return should_ask_epds(mother_id, new_session)
    mother = session.get(Mother, mother_id)
    if mother is None:
        return answer(False, "unknown mother")

    # day 0 is discharge; if she was never enrolled, fall back to her first use
    start = mother.discharge_date or mother.created_at.date()
    day = (now().date() - start).days
    taken = session.scalars(select(EpdsResult.created_at).where(EpdsResult.mother_id == mother_id)).all()

    # scheduled days stay due until answered
    milestones = [42, 14] + ([7] if mother.low_start else [])
    reached = next((m for m in milestones if day >= m), None)
    if reached and not any((when.date() - start).days >= reached for when in taken):
        return answer(True, f"day {reached} check" + (" (low start)" if reached == 7 else ""))

    if any(now() - when < timedelta(days=REPEAT_AFTER_DAYS) for when in taken):
        return answer(False, f"already answered in the last {REPEAT_AFTER_DAYS} days")
    if voice_decision(session, mother_id)["fire"]:
        return answer(True, "voice trigger: several low check-ins this week")
    if tracking_score(mother_id, session=session)["tracking_score"] >= TRACKING_SCORE_DUE:
        return answer(True, f"tracking score is {TRACKING_SCORE_DUE} or more")

    last_entry = session.scalar(
        select(func.max(DiaryEntry.created_at)).where(DiaryEntry.mother_id == mother_id)
    )
    quiet_since = last_entry.date() if last_entry else start
    if (now().date() - quiet_since).days >= SILENT_DAYS:
        return answer(True, f"no diary entry for {SILENT_DAYS} days or more")
    return answer(False, "not due")
