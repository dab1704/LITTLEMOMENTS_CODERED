"""Shruti on the Talk screen: speech to text, then the SAME safety gate the diary uses.

Order is fixed: transcribe -> safety gate on the FULL text -> alerts (raise only) -> topic -> scripted reply key.
The transcript lives only in local variables here: it is never logged, stored or sent to the phone.
Saved: when, source, heard, topic label and gate level (TalkListen). Sent to the phone: heard, reply_key,
and for REFER / EMERGENCY the same safety fields the diary response carries.
"""
from datetime import timedelta

from sqlalchemy import select

from backend import community
from backend.asr import intent as topics
from backend.asr import replies
from backend.asr.transcribe import transcribe_detailed
from backend.db import Alert, AlertNote, TalkListen
from backend.loop import CLOSED, MONITOR_REPEAT_HOURS, NOT_MISSED, emergency_help, raise_alert
from backend.safety.gate import check_text
from backend.safety.rules import combine

NOTHING = {"heard": False, "reply_key": None}


def open_levels(session, mother_id):
    """The levels of her alerts that are not closed: the concern that already exists. Never changed here."""
    return session.scalars(select(Alert.level).where(
        Alert.mother_id == mother_id, Alert.status.not_in(CLOSED), NOT_MISSED)).all()


def raise_from_words(session, mother_id, level, when):
    """Raise only. REFER / EMERGENCY always make an alert (as a diary entry does). MONITOR joins an open one."""
    if level in ("EMERGENCY", "REFER"):
        raise_alert(session, mother_id, level, source=" from her spoken words", kind="talk_words")
    elif level == "MONITOR":
        recent = session.scalar(select(Alert.id).where(
            Alert.mother_id == mother_id, Alert.level == "MONITOR", Alert.status == "open", NOT_MISSED,
            Alert.created_at > when - timedelta(hours=MONITOR_REPEAT_HOURS),
        ).order_by(Alert.id.desc()).limit(1))
        if recent is None:
            raise_alert(session, mother_id, "MONITOR", source=" from her spoken words", kind="talk_words")
        else:      # a note on the open alert; it is never closed or lowered
            session.add(AlertNote(alert_id=recent, by="system",
                                  note="Another Talk recording also matched a MONITOR phrase. No transcript is kept."))


def listen(session, mother_id, wav_path, voice_fired, when):
    """Returns the extra /voice fields. The caller has already saved the voice result."""
    outcome = transcribe_detailed(wav_path, "en")
    if outcome.get("reason") == "disabled":          # ASR_ENABLED is not 1: nothing at all happens
        return dict(NOTHING)
    text = outcome.get("text") if outcome.get("status") == "recognized" else None
    if not text:                                      # failed, timed out or heard nothing: voice result stands
        session.add(TalkListen(mother_id=mother_id, created_at=when, source="talk", heard=False))
        session.commit()
        return dict(NOTHING)

    gate = check_text(text)                           # the FULL transcript, before anything else reads it
    level = combine([gate["level"]])
    raise_from_words(session, mother_id, level, when)
    topic = topics.classify(text)                     # only after the gate
    del text
    # the reply follows the combined concern: her words, a voice trigger and any alert already open
    combined = combine([level, "MONITOR" if voice_fired else "ROUTINE", *open_levels(session, mother_id)])
    reply_key = replies.reply_for(topic, combined)
    session.add(TalkListen(mother_id=mother_id, created_at=when, source="talk", heard=True,
                           intent=topic, gate_level=level))
    session.commit()

    out = {"heard": True, "reply_key": reply_key}
    # the same safety fields POST /diary returns, so the phone's existing handling shows the Help path
    if level == "EMERGENCY":
        out.update({"screen": "emergency", **emergency_help()})
    elif level == "REFER":
        out["screen"] = "refer"
    if level in ("EMERGENCY", "REFER"):
        out.update(community.community_fields(session, mother_id, level))
    return out
