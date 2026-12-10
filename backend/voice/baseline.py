"""Compare a mother only with HER OWN earlier voice."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import VoiceClip, engine

BASELINE_CLIPS = 5      # use her first 5 good clips
MIN_CLIPS = 3           # but we need at least 3
LOW_RATIO = 0.75        # "low" = 25% or more below her baseline


def baseline_spread(mother_id, session):
    """Average pitch spread of her first good clips, or None if too few."""
    spreads = session.scalars(
        select(VoiceClip.pitch_spread_semitones)
        .where(VoiceClip.mother_id == mother_id, VoiceClip.ok)
        .order_by(VoiceClip.created_at, VoiceClip.id)
        .limit(BASELINE_CLIPS)
    ).all()
    if len(spreads) < MIN_CLIPS:
        return None
    return sum(spreads) / len(spreads)


def compare(mother_id, new_spread, session=None):
    """Return "building_baseline", "normal" or "low".

    Call this BEFORE saving the new clip, so it is not part of its own baseline.
    """
    if session is None:
        with Session(engine) as new_session:
            return compare(mother_id, new_spread, new_session)
    baseline = baseline_spread(mother_id, session)
    if baseline is None:
        return "building_baseline"
    return "low" if new_spread <= baseline * LOW_RATIO else "normal"
