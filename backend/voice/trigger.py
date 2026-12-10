"""Decide when to check in gently. This is a trigger, never a diagnosis."""
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db import VoiceClip, engine, now
from backend.safety.rules import combine

LOW_CLIPS_NEEDED = 3
DAYS = 7


def voice_trigger(mother_id, session=None):
    """True if she has 3 or more "low" clips in the last 7 days."""
    if session is None:
        with Session(engine) as new_session:
            return voice_trigger(mother_id, new_session)
    count = session.scalar(
        select(func.count())
        .select_from(VoiceClip)
        .where(
            VoiceClip.mother_id == mother_id,
            VoiceClip.comparison == "low",
            VoiceClip.created_at >= now() - timedelta(days=DAYS),
        )
    )
    return count >= LOW_CLIPS_NEEDED


def add_voice_signal(mother_id, level, session=None):
    """Mix the voice signal into a level. It can raise it, never lower it."""
    signal = "MONITOR" if voice_trigger(mother_id, session) else "ROUTINE"
    return combine([level, signal])
