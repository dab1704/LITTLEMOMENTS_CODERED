"""Connects the database and alerts to Shreyas's voice v2 functions.

Voice is a trigger for an early check-in, never a diagnosis. The only alert it
can create is MONITOR (through raise_voice_alert).
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

import logging

from backend import config, talk_asr
from backend.db import Alert, AlertNote, AuditLog, Mother, VoiceMeasure
from backend.db import now as utc_now
from backend.loop import IS_VOICE, VOICE_ALERT_DAYS, raise_voice_alert, refresh_stale_alerts, run_safely
from backend.postpartum import days_postpartum
from backend.voice_view import SOURCES, measures, row_to_clip

log = logging.getLogger(__name__)
BASELINE_DAYS = 56
RECENT_DAYS = 7
NOT_BEFORE_DAY = 14      # no voice alert on postpartum day 14 or earlier


DEMO_BACKDATE_DAYS = 90      # demo mode: a clip may be dated at most this many days ago


def demo_recorded_at(mother_id, text):
    """The date a DEMO clip should carry, or None for "now".

    Only in demo mode (MINDMOM_DEMO=1). Outside demo mode the field is ignored completely (no error),
    so a real mother can never backdate a clip. In demo mode it is accepted only for DEMO- mothers,
    never in the future and never more than 90 days back; anything else raises ValueError (a 400).
    """
    if not config.DEMO_MODE or not text:
        return None
    if not str(mother_id).startswith("DEMO-"):
        raise ValueError("recorded_at is only for DEMO- mothers")
    try:
        when = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("recorded_at must be an ISO date and time") from None
    if when.tzinfo:      # the database holds UTC without a time zone
        when = when.astimezone(timezone.utc).replace(tzinfo=None)
    today = utc_now()
    if when > today:
        raise ValueError("recorded_at cannot be in the future")
    if when < today - timedelta(days=DEMO_BACKDATE_DAYS):
        raise ValueError(f"recorded_at cannot be more than {DEMO_BACKDATE_DAYS} days ago")
    return when


def _v2():
    """The only place his code is imported, so the app starts without it."""
    from backend.voice.v2.analyse import analyse_clip
    from backend.voice.v2.monitor import should_voice_monitor
    return analyse_clip, should_voice_monitor


def _clip_to_row(mother_id, clip, when, source="talk"):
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
        p_voice_concern=clip.get("p_voice_concern"), engine=clip.get("engine") or "unknown", source=source,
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


def _clips(session, mother_id, since, usable_only=False, source=None):
    return [row_to_clip(row) for row in measures(session, mother_id, since, source)
            if row.usable or not usable_only]


def raise_with_note(session, mother_id, latest, sources=("talk",)):
    raise_voice_alert(session, mother_id)      # at most one per week
    alert_id = session.scalar(select(Alert.id).where(
        Alert.mother_id == mother_id, IS_VOICE,
        Alert.created_at > utc_now() - timedelta(days=VOICE_ALERT_DAYS),
    ).order_by(Alert.id.desc()).limit(1))
    if alert_id is None:      # a community mother makes no alert, so there is nothing to add a note to
        return
    movers = ", ".join(str(m) for m in latest.get("top_movers") or []) or "not given"
    where = " and ".join("baby diary" if name == "baby" else "Talk" for name in sources)
    session.add(AlertNote(alert_id=alert_id, by="system",
                          note=f"Voice measures that moved most: {movers}. Source: {where}."))
    session.add(AuditLog(who="system", what=f"added a voice note to alert {alert_id}"))


def process_voice(session, mother_id, wav_path, now=None, source="talk", listen=False):
    """Analyse one wav, store its numbers, maybe ask for an early check-in.

    source is "talk" or "baby". Each source has its own baseline and its own 3-low-clips check;
    the two are never mixed. If either fires, the usual MONITOR alert is made.

    listen=True (the Talk screen only) also runs speech recognition on the clip while its wav still exists:
    see backend/talk_asr.py. It never changes the voice result above, whatever happens there.

    Saves its own changes. Returns no level and no score.
    """
    if source not in SOURCES:
        raise ValueError("source must be talk or baby")
    when = now or utc_now()
    analyse_clip, should_voice_monitor = _v2()
    mother = session.get(Mother, mother_id)
    if mother is None:
        mother = Mother(id=mother_id)
        session.add(mother)
        session.flush()

    # read the baseline first, so the new clip is not part of it
    baseline = _clips(session, mother_id, when - timedelta(days=BASELINE_DAYS), usable_only=True, source=source)
    returned = analyse_clip(wav_path, baseline, language=None)
    returned = [returned] if isinstance(returned, dict) else list(returned)
    returned = [_baseline_building(clip) for clip in returned]
    session.add_all([_clip_to_row(mother_id, clip, when, source) for clip in returned])
    session.flush()

    days = days_postpartum(mother, when.date())
    # should_voice_monitor wants her whole recent history (it counts the clips that
    # make her baseline, and looks at the last 7 days by itself)
    # each source is judged on its own clips only; either one firing is enough
    firing = [name for name in SOURCES
              if _fire(should_voice_monitor(_clips(session, mother_id, when - timedelta(days=BASELINE_DAYS), source=name), days, when))]
    fire = bool(firing) and days > NOT_BEFORE_DAY
    latest = returned[-1] if returned else {"abstain_reason": "no result"}
    if fire:
        raise_with_note(session, mother_id, latest, firing)
    session.commit()      # save the clip first, so a failed stale check cannot lose it
    run_safely(session, refresh_stale_alerts, now=when, mother_id=mother_id)
    result = {"usable": bool(latest.get("usable")), "abstain_reason": latest.get("abstain_reason"),
              "duration_s": latest.get("duration_s") or 0.0, "checkin_early": fire,
              "heard": False, "reply_key": None}
    if listen and source == "talk":      # never the baby-diary copy; the first recording does not ask for it
        try:
            result.update(talk_asr.listen(session, mother_id, wav_path, fire, when))
        except Exception as error:      # the voice result is already saved, so it stays exactly as it was
            session.rollback()
            log.warning("talk speech step failed (%s)", type(error).__name__)      # the type only, never any text
    return result
