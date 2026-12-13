"""GET /staff/mothers/{mother_id}/voice-trend: her stored voice numbers, for the staff chart.

Read only. It sends numbers and reasons, never audio, a file path or a transcript.
Voice change from her own baseline is a pilot signal, not a diagnosis.
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.auth import current_staff
from backend.db import COMMUNITY, Mother, get_session, now as utc_now
from backend.postpartum import days_postpartum
from backend.voice.v2.baseline import FEATURES, LOW_P, baseline_stats
from backend.voice.v2.monitor import window_start
from backend.voice_view import HISTORY_DAYS, SOURCES, measures, row_to_clip, top_movers, voice_decision

router = APIRouter()
BAND_WIDTH = 1.0   # the normal band is her median +/- 1 floor (the same unit her z scores use)


def may_see(mother):
    """Who staff may open: enrolled mothers who consented to the care team, and self-joined (community) mothers.

    A self-joined mother is shown to staff on the "Self-joined" tab, labelled as not linked to a care team.
    Nobody on staff can contact her, and the app never tells her anyone was told.
    """
    return mother is not None and (mother.cohort == COMMUNITY or (
        mother.enrolled_by is not None and mother.consent_care_team))


def baseline_view(clips):
    """Per feature {"median", "band_low", "band_high"}, or None while she has fewer than 5 usable clips."""
    stats = baseline_stats(clips)
    if stats is None:
        return None
    return {name: {"median": s["median"],
                   "band_low": s["median"] - BAND_WIDTH * s["floor"],
                   "band_high": s["median"] + BAND_WIDTH * s["floor"]} for name, s in stats.items()}


def clip_view(row, mother, when=None):
    """One clip as numbers only. An abstained clip keeps its reason and has no features.

    "low" = a usable clip with p >= 0.6. "counted" = a low clip inside the monitor's 7-day window,
    i.e. one of the clips the monitor rule counts. Read only: nothing here decides an alert.
    """
    features = row.features or {}
    low = bool(row.usable and row.p_voice_concern is not None and row.p_voice_concern >= LOW_P)
    counted = low and when is not None and row.recorded_at >= window_start(when)
    return {"low": low, "counted": counted, "recorded_at": row.recorded_at.isoformat() + "Z", "usable": row.usable,
            "source": row.source or "talk", "days_postpartum": days_postpartum(mother, row.recorded_at.date()),
            "abstain_reason": row.abstain_reason, "p_voice_concern": row.p_voice_concern,
            "features": {name: features.get(name) for name in FEATURES}}


@router.get("/staff/mothers/{mother_id}/voice-trend", dependencies=[Depends(current_staff)])
def voice_trend(mother_id: str, source: str = Query("talk"), session: Session = Depends(get_session)):
    mother = session.get(Mother, mother_id)
    if not may_see(mother):
        raise HTTPException(404, "Mother not found")      # same answer as the other staff endpoints
    if source not in SOURCES:
        raise HTTPException(400, "source must be talk or baby")
    when = utc_now()
    rows = measures(session, mother_id, when - timedelta(days=HISTORY_DAYS), source)      # one source, its own baseline
    latest_z = next((row.z for row in reversed(rows) if row.usable and row.z), None)
    every = measures(session, mother_id, when - timedelta(days=HISTORY_DAYS))      # for the two chips only
    counts = {name: sum(1 for row in every if (row.source or "talk") == name) for name in SOURCES}
    return {"mother_id": mother_id, "source": source, "clip_counts": counts, "days": HISTORY_DAYS, "days_postpartum": days_postpartum(mother, when.date()),
            "clips": [clip_view(row, mother, when) for row in rows],
            "baseline": baseline_view([row_to_clip(row) for row in rows]),
            "top_movers": top_movers(latest_z),
            "voice_decision": voice_decision(session, mother_id, when, source)}
