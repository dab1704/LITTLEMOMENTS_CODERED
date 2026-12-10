"""Connects the database and alerts to Shreyas's voice v2 functions.

Voice is a trigger for an early check-in, never a diagnosis. The only alert it
can create is MONITOR (through raise_voice_alert).
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from backend.db import Alert, AlertNote, AuditLog, Mother, VoiceMeasure
from backend.db import now as utc_now
from backend.loop import VOICE_ALERT_DAYS, raise_voice_alert
from backend.postpartum import days_postpartum

BASELINE_DAYS = 56
RECENT_DAYS = 7
NOT_BEFORE_DAY = 14      # no voice alert on postpartum day 14 or earlier


def _v2():
    """The only place his code is imported, so the app starts without it."""
    from backend.voice.v2.analyse import analyse_clip
    from backend.voice.v2.monitor import should_voice_monitor
    return analyse_clip, should_voice_monitor


def _row_to_clip(row):
    """A database row in the shape his functions expect."""
    # ASSUMPTION: confirm the keys against backend/voice/v2/README.md after the merge
    return {"recorded_at": row.recorded_at, "usable": row.usable, "features": row.features,
            "p_voice_concern": row.p_voice_concern}


def _clip_to_row(mother_id, clip, when):
    """One clip returned by analyse_clip, as a database row. No audio, no path."""
    # ASSUMPTION: confirm the keys against backend/voice/v2/README.md after the merge
    recorded = clip.get("recorded_at") or when
    if isinstance(recorded, str):
        recorded = datetime.fromisoformat(recorded)
    if recorded.tzinfo:      # the database holds UTC without a time zone
        recorded = recorded.astimezone(timezone.utc).replace(tzinfo=None)
    return VoiceMeasure(
        mother_id=mother_id, recorded_at=recorded, duration_s=clip.get("duration_s") or 0.0,
        usable=bool(clip.get("usable")), abstain_reason=clip.get("abstain_reason"),
        features=clip.get("features"), z=clip.get("z"),
        p_voice_concern=clip.get("p_voice_concern"), engine=clip.get("engine") or "unknown",
    )


def _baseline_building(clip):
    """Keep clips measured while she has fewer than 5 clips.

    analyse_clip abstains with "baseline_below_5_clips" for her first clips, but it
    still measured her four features. If we stored those as unusable, her baseline
    could never reach 5 clips and every later clip would abstain too.
    """
    if clip.get("abstain_reason") == "baseline_below_5_clips" and clip.get("features"):
        return {**clip, "usable": True, "abstain_reason": None}
    return clip


def _fire(decision):
    """Read should_voice_monitor's answer. Anything unclear is an error, not a yes."""
    # ASSUMPTION: a bool, or a dict / object with "fire"
    if isinstance(decision, dict):
        decision = decision["fire"]
    decision = getattr(decision, "fire", decision)
    if not isinstance(decision, bool):
        raise TypeError(f"should_voice_monitor gave no clear yes or no: {decision!r}")
    return decision


def _clips(session, mother_id, since, usable_only=False):
    query = select(VoiceMeasure).where(
        VoiceMeasure.mother_id == mother_id, VoiceMeasure.recorded_at >= since
    ).order_by(VoiceMeasure.recorded_at, VoiceMeasure.id)
    if usable_only:
        query = query.where(VoiceMeasure.usable)
    return [_row_to_clip(row) for row in session.scalars(query)]


def _raise_with_note(session, mother_id, latest):
    raise_voice_alert(session, mother_id)      # at most one per week
    alert_id = session.scalar(select(Alert.id).where(
        Alert.mother_id == mother_id, Alert.entry_id.is_(None), Alert.epds_id.is_(None),
        Alert.created_at > utc_now() - timedelta(days=VOICE_ALERT_DAYS),
    ).order_by(Alert.id.desc()).limit(1))
    movers = ", ".join(str(m) for m in latest.get("top_movers") or []) or "not given"
    session.add(AlertNote(alert_id=alert_id, by="system", note=f"Voice measures that moved most: {movers}"))
    session.add(AuditLog(who="system", what=f"added a voice note to alert {alert_id}"))


def process_voice(session, mother_id, wav_path, now=None):
    """Analyse one wav, store its numbers, maybe ask for an early check-in.

    The caller commits. Returns no level and no score.
    """
    when = now or utc_now()
    analyse_clip, should_voice_monitor = _v2()
    mother = session.get(Mother, mother_id)
    if mother is None:
        mother = Mother(id=mother_id)
        session.add(mother)
        session.flush()

    # read the baseline first, so the new clip is not part of it
    baseline = _clips(session, mother_id, when - timedelta(days=BASELINE_DAYS), usable_only=True)
    returned = analyse_clip(wav_path, baseline, language=None)
    returned = [returned] if isinstance(returned, dict) else list(returned)
    returned = [_baseline_building(clip) for clip in returned]
    session.add_all([_clip_to_row(mother_id, clip, when) for clip in returned])
    session.flush()

    days = days_postpartum(mother, when.date())
    # should_voice_monitor wants her whole recent history (it counts the clips that
    # make her baseline, and looks at the last 7 days by itself)
    history = _clips(session, mother_id, when - timedelta(days=BASELINE_DAYS))
    fire = _fire(should_voice_monitor(history, days, when)) and days > NOT_BEFORE_DAY
    latest = returned[-1] if returned else {"abstain_reason": "no result"}
    if fire:
        _raise_with_note(session, mother_id, latest)
    return {"usable": bool(latest.get("usable")), "abstain_reason": latest.get("abstain_reason"),
            "duration_s": latest.get("duration_s") or 0.0, "checkin_early": fire}
