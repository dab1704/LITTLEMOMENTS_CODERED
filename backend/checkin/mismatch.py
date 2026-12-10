"""Notice when the EPDS answers and the diary point different ways.

This is only a prompt for a gentle conversation. It says nothing about why.
"""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.checkin.adaptive import SELF_HARM, covered_topics
from backend.db import DiaryEntry, EpdsResult, engine, now

NOTE = "Answers and diary differ: check gently"
DISTRESS_TOPICS = 4     # this many concerning topics = a distressed diary
DAYS = 7


def mismatch(mother_id, session=None):
    """Compare her latest EPDS with the last 7 days of diary. Return NOTE or None."""
    if session is None:
        with Session(engine) as new_session:
            return mismatch(mother_id, new_session)
    result = session.scalars(
        select(EpdsResult).where(EpdsResult.mother_id == mother_id).order_by(EpdsResult.id.desc())
    ).first()
    levels = session.scalars(
        select(DiaryEntry.level).where(
            DiaryEntry.mother_id == mother_id,
            DiaryEntry.created_at >= now() - timedelta(days=DAYS),
        )
    ).all()
    if result is None or not levels:    # nothing to compare
        return None

    covered = covered_topics(mother_id, DAYS, session)
    concerning = sum(signal == "concerning" for signal in covered.values())
    safety_flag = any(level in ("REFER", "EMERGENCY") for level in levels)
    distressed = safety_flag or concerning >= DISTRESS_TOPICS or covered.get(SELF_HARM) == "concerning"
    calm = not safety_flag and concerning == 0

    flagged = result.flag or result.item10_points > 0
    if (flagged and calm) or (not flagged and distressed):
        return NOTE
    return None
