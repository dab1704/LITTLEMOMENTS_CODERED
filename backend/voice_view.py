"""What staff see about her voice. Read only: it never creates or changes an alert.

Voice change vs her own baseline is a pilot signal, not a diagnosis.
"""
from datetime import timedelta

from sqlalchemy import select

from backend.db import Mother, VoiceMeasure, now as utc_now
from backend.postpartum import days_postpartum
from backend.voice.v2.baseline import FEATURES, ordered_movers, signed_z
from backend.voice.v2.monitor import should_voice_monitor, window_start

HISTORY_DAYS = 56


def row_to_clip(row):
    """A database row in the shape the v2 functions expect."""
    return {"recorded_at": row.recorded_at, "usable": row.usable, "features": row.features,
            "p_voice_concern": row.p_voice_concern}


def top_movers(z):
    """Feature names, the most worrying first. Empty when there is no z."""
    if not z or not all(name in z for name in FEATURES):
        return []
    return ordered_movers(signed_z(z))


def measures(session, mother_id, since):
    """Her VoiceMeasure rows from "since" on, oldest first."""
    return session.scalars(select(VoiceMeasure).where(
        VoiceMeasure.mother_id == mother_id, VoiceMeasure.recorded_at >= since
    ).order_by(VoiceMeasure.recorded_at, VoiceMeasure.id)).all()


def voice_decision(session, mother_id, now=None):
    """{"fire", "reason", "low_clip_count"} for this mother, as of now."""
    when = now or utc_now()
    mother = session.get(Mother, mother_id)
    if mother is None:
        return {"fire": False, "reason": "unknown_mother", "low_clip_count": 0}
    rows = measures(session, mother_id, when - timedelta(days=HISTORY_DAYS))
    return should_voice_monitor([row_to_clip(r) for r in rows], days_postpartum(mother, when.date()), when)


def voice_detail(session, mother_id, now=None):
    """Her clips from the last 7 calendar days, for the staff screen."""
    when = now or utc_now()
    return [{"recorded_at": row.recorded_at.isoformat() + "Z", "usable": row.usable,
             "abstain_reason": row.abstain_reason, "p_voice_concern": row.p_voice_concern,
             "z": row.z, "top_movers": top_movers(row.z)}
            for row in measures(session, mother_id, window_start(when))]
