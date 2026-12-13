"""The closed referral loop: alerts, escalation, banner and doctor queue.

open -> acknowledged -> contacted -> booked -> attended -> outcome
(or dismissed by a doctor, with a written reason)
"declined" and "lost_to_followup" can close it from any step after "open".

Escalating adds the alert to the on-call staff's on_call_list (shown in the app)
and writes a log line. It does NOT send an SMS or make a phone call.
"""
import logging
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, StringConstraints
from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.orm import Session

from backend import config
from backend.auth import bearer, current_staff, require_role
from backend.checkin.adaptive import SELF_HARM, tracking_score
from backend.checkin.epds import MONITOR_AT, REFER_AT
from backend.checkin.mismatch import NOTE
from backend.checkin.mother_session import fingerprint
from backend.checkin.schedule import SILENT_DAYS
from backend.db import (COMMUNITY, AdaptiveAnswer, Alert, AlertNote, AuditLog, DiaryEntry, EpdsResult, Mother, MotherSession, OnCallListItem, Staff,
                        VoiceMeasure, get_session, now)
from backend.db import now as utc_now
from backend.talk_topics import talk_topics
from backend.voice.v2.audio import MIN_DURATION_S
from backend.voice.v2.baseline import LOW_P, MIN_BASELINE_CLIPS
from backend.voice.v2.monitor import BLUES_GATE_DAYS, MIN_LOW_CLIPS, WINDOW_DAYS
from backend.voice_view import voice_decision, voice_detail

STEPS = ["open", "acknowledged", "contacted", "booked", "attended", "outcome"]
CLOSED = ("outcome", "dismissed")
OUTCOMES = Literal["helped", "referred_on", "declined", "lost_to_followup"]
EARLY_OUTCOMES = ("declined", "lost_to_followup")
VOICE_REASON = "Voice change vs her own baseline (pilot signal, not a diagnosis)"
VOICE_ALERT_DAYS = 7
MONITOR_REPEAT_HOURS = 24
CAN_ACT = require_role("doctor", "on_call_phc")
STATEMENT = "Screening flag, not a diagnosis"
TRACKING_SCORE_MONITOR = 4
MISSED_REASON = f"No diary entry for {SILENT_DAYS} days or more (quiet check, not a diagnosis)"
MISSED_REPEAT_DAYS = 7
MISSED_LAST_DAY = 56
BEREAVEMENT_REASON = ("Baby outcome recorded as lost: clinician contact recommended "
                      "(team rule, not validated)")
VOICE_STALE_NOTE = "Voice change no longer present, please review and close"
VOICE_BACK_NOTE = "Voice change present again"
WRITTEN_NOTE = "She has written again, please review and close"
# a missed-days alert must never stand in for, or hide, any other alert
NOT_MISSED = or_(Alert.kind.is_(None), Alert.kind != "missed_days")
IS_VOICE = or_(Alert.kind == "voice",
               and_(Alert.kind.is_(None), Alert.entry_id.is_(None), Alert.epds_id.is_(None)))

log = logging.getLogger("uvicorn.error")
router = APIRouter()
Written = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class NoteIn(BaseModel):
    note: Written


class DismissIn(BaseModel):
    reason: Written


class AdvanceIn(BaseModel):
    note: Written
    to: str | None = None              # optional: the step you expect to move to
    outcome: OUTCOMES | None = None    # for the last step, or an early decline / loss


def emergency_help():
    return {
        "message": "We're here with you. Please talk to someone now.",
        "helplines": [
            {"name": "Tele MANAS", "number": "14416"},
            {"name": "Emergency", "number": "112"},
        ],
    }


def raise_alert(session, mother_id, level, entry_id=None, epds_id=None, source="", kind=None):
    """Add an alert and write it to the audit log. The caller commits.

    A community mother (signed up by herself) gets no alert: nobody on staff can contact her.
    Then this returns None. The safety tier is still worked out and returned to her by the caller.
    """
    mother = session.get(Mother, mother_id)
    if mother is not None and mother.cohort == COMMUNITY:
        session.add(AuditLog(who="system", what=f"no alert made for community mother {mother_id} ({level}): no staff contact"))
        return None
    alert = Alert(mother_id=mother_id, entry_id=entry_id, epds_id=epds_id, level=level, kind=kind)
    session.add(alert)
    session.flush()
    about = f"entry {entry_id}" if entry_id else f"EPDS result {epds_id}" if epds_id else f"mother {mother_id}"
    what = f"created alert {alert.id} ({level}) for {about}{source}"
    session.add(AuditLog(who="system", what=what))
    return alert


def record_bereavement(session, mother, who):
    """Team rule, not validated, needs clinician review. The caller commits.

    Used at enrolment AND by the baby-outcome update. Safe to call again.
    """
    if not mother.bereavement:
        mother.bereavement = True       # never switched off by the app
        session.add(AuditLog(who=who, what=f"bereavement recorded for mother {mother.id}"))
    already = session.scalar(select(Alert.id).where(
        Alert.mother_id == mother.id, Alert.kind == "bereavement").limit(1))
    if already is None:
        raise_alert(session, mother.id, "REFER", source=" from baby outcome", kind="bereavement")


def raise_monitor_alert(session, mother_id, entry):
    """MONITOR alert for a diary entry or check-in answer. Quiet: no banner, never escalates.

    If she already has an open MONITOR alert from the last 24 hours, the entry
    is added to that alert's notes instead.
    """
    recent = session.scalar(select(Alert.id).where(
        Alert.mother_id == mother_id, Alert.level == "MONITOR", Alert.status == "open", NOT_MISSED,
        Alert.created_at > now() - timedelta(hours=MONITOR_REPEAT_HOURS),
    ).order_by(Alert.id.desc()).limit(1))
    if recent is None:
        raise_alert(session, mother_id, "MONITOR", entry_id=entry.id, source=" from her own words")
        return
    # the matched phrases, not her whole diary text
    note = f"Another entry (entry {entry.id}) was also MONITOR. Matched: {', '.join(entry.matched)}"
    session.add(AlertNote(alert_id=recent, by="system", note=note))
    session.add(AuditLog(who="system", what=f"added entry {entry.id} to open MONITOR alert {recent}"))


def is_voice_alert(alert):
    """Rows made before "kind" existed: voice was the only one with no entry and no EPDS."""
    if alert.kind is None:
        return alert.entry_id is None and alert.epds_id is None
    return alert.kind == "voice"


def raise_voice_alert(session, mother_id):
    """Add a MONITOR alert, at most one per mother per week. Never edits others."""
    recent = session.scalar(select(Alert.id).where(
        Alert.mother_id == mother_id, IS_VOICE,
        Alert.created_at > now() - timedelta(days=VOICE_ALERT_DAYS),
    ).limit(1))
    if recent is None:
        raise_alert(session, mother_id, "MONITOR", source=" from voice trigger", kind="voice")


def raise_mismatch_alert(session, result):
    """MONITOR alert for "answers and diary differ". Never edits an alert.

    If she already has an unclosed alert it is MONITOR or higher, so a new one
    would not raise her level: the note shows on that alert in the queue.
    """
    unclosed = session.scalar(select(Alert.id).where(
        Alert.mother_id == result.mother_id, Alert.status.not_in(CLOSED), NOT_MISSED).limit(1))
    if unclosed is None:
        raise_alert(session, result.mother_id, "MONITOR", epds_id=result.id, source=" from mismatch")
    else:
        what = f"mismatch noted for EPDS result {result.id}; alert {unclosed} already open"
        session.add(AuditLog(who="system", what=what))


def stamp(value):
    return value and value.isoformat() + "Z"


def epds_reason(result):
    """Plain reason shown to the clinician for an EPDS alert."""
    # a ROUTINE result only ever has an alert because of a mismatch
    reasons = [NOTE if result.level == "ROUTINE" else f"EPDS total {result.total}"]
    if result.item10_points > 0:
        reasons.append("item 10 (self-harm) above 0")
    if result.provisional:
        reasons.append("PROVISIONAL: Kannada team translation, not validated")
    return "; ".join(reasons)


TALK_WORDS_REASON = "Her spoken words on the Talk screen matched a safety phrase (no transcript is kept)"


def alert_reason(alert, result, session):
    """The one-line "why" for an alert, or None for a diary text alert."""
    if is_voice_alert(alert):
        return VOICE_REASON
    if alert.kind == "missed_days":
        return MISSED_REASON
    if alert.kind == "bereavement":
        return BEREAVEMENT_REASON
    if alert.kind == "talk_words":
        return TALK_WORDS_REASON
    if result:
        return epds_reason(result)
    answered = session.scalar(select(AdaptiveAnswer).where(AdaptiveAnswer.entry_id == alert.entry_id))
    if answered is None:
        return None
    if answered.topic == SELF_HARM and answered.signal == "concerning":
        return "Check-in answer on self-harm was not a clear 'never'"
    return f"Check-in answer about {answered.topic}"


def alert_to_dict(alert, session):
    result = session.get(EpdsResult, alert.epds_id) if alert.epds_id else None
    mother = session.get(Mother, alert.mother_id)
    # her first name, only if she chose to show it (staff screens show it large, the code underneath)
    name = {"first_name": mother.first_name} if mother is not None and mother.first_name else {}
    return {
        **name,
        "talk_topics": talk_topics(session, alert.mother_id),      # counts only; never changes level, order or alerts
        "id": alert.id,
        "mother_id": alert.mother_id,
        "level": alert.level,
        "status": alert.status,
        "entry_id": alert.entry_id,
        "epds_id": alert.epds_id,
        "note": result.note if result else None,
        "why_flagged": alert_reason(alert, result, session),
        "created_at": stamp(alert.created_at),
        "acknowledged_by": alert.acknowledged_by,
        "acknowledged_at": stamp(alert.acknowledged_at),
        "escalated_at": stamp(alert.escalated_at),
        "outcome": alert.outcome,
        "dismissed_by": alert.dismissed_by,
        "dismiss_reason": alert.dismiss_reason,
        "kind": alert.kind,
        "stale": alert.stale,
    }


def find_alert(session, alert_id):
    alert = session.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(404, "Alert not found")
    return alert


def change(session, alert, **values):
    """Change an alert only if nobody else changed its status in the meantime."""
    done = session.execute(
        update(Alert).where(Alert.id == alert.id, Alert.status == alert.status).values(**values)
    )
    if done.rowcount == 0:
        raise HTTPException(409, "Alert was changed by someone else. Reload it.")


def saved(session, alert):
    session.commit()
    session.refresh(alert)
    return alert_to_dict(alert, session)


# --- escalation ---

def escalate_overdue(session):
    """Add alerts that stayed "open" too long to the on-call staff's on_call_list."""
    emergency_cutoff = now() - timedelta(minutes=config.ESCALATE_AFTER_MINUTES)
    refer_cutoff = now() - timedelta(hours=config.ESCALATE_REFER_HOURS)
    overdue = session.scalars(select(Alert).where(
        Alert.status == "open", Alert.escalated_at.is_(None),
        or_(and_(Alert.level == "EMERGENCY", Alert.created_at <= emergency_cutoff),
            and_(Alert.level == "REFER", Alert.created_at <= refer_cutoff)),
    )).all()
    on_call = session.scalars(select(Staff).where(Staff.role == "on_call_phc")).all()
    for alert in overdue:
        change(session, alert, escalated_at=now())
        session.add(AuditLog(who="system", what=f"escalated alert {alert.id} ({alert.level})"))
        session.add_all([OnCallListItem(staff_id=s.id, alert_id=alert.id) for s in on_call])
        log.warning("ESCALATED alert %s (%s). Added to on_call_list for %s staff. No SMS or call sent.",
                    alert.id, alert.level, len(on_call))
    session.commit()
    return len(overdue)


# --- quiet checks: stale notes and missed days. Neither one ever closes an alert ---

def run_safely(session, check, **arguments):
    """A failed quiet check must not break anything else."""
    try:
        check(session, **arguments)
    except Exception as error:
        session.rollback()
        # only the error type: the message could contain her data
        log.error("%s failed: %s", getattr(check, "__name__", "check"), type(error).__name__)


def set_stale(session, alert, stale, when, note):
    alert.stale, alert.stale_at = stale, when if stale else None
    session.add(AlertNote(alert_id=alert.id, by="system", note=note))
    session.add(AuditLog(who="system", what=f"alert {alert.id}: stale = {stale}"))


def routine_epds_since(session, alert):
    """Is her newest EPDS since the alert ROUTINE, with no low clip recorded after it?"""
    result = session.scalar(select(EpdsResult).where(
        EpdsResult.mother_id == alert.mother_id, EpdsResult.created_at > alert.created_at,
    ).order_by(EpdsResult.created_at.desc(), EpdsResult.id.desc()).limit(1))
    if result is None or result.level != "ROUTINE":
        return False
    newer_low = session.scalar(select(VoiceMeasure.id).where(
        VoiceMeasure.mother_id == alert.mother_id, VoiceMeasure.usable,
        VoiceMeasure.p_voice_concern >= LOW_P, VoiceMeasure.recorded_at > result.created_at).limit(1))
    return newer_low is None


def refresh_stale_alerts(session, now=None, mother_id=None):
    """Mark unclosed voice and missed-days alerts that a human should look at again.

    Safe to call again and again: a note is added only when "stale" changes.
    """
    when = now or utc_now()
    query = select(Alert).where(Alert.status.not_in(CLOSED), or_(IS_VOICE, Alert.kind == "missed_days"))
    if mother_id is not None:
        query = query.where(Alert.mother_id == mother_id)
    for alert in session.scalars(query).all():
        if alert.kind == "missed_days":
            written = session.scalar(select(DiaryEntry.id).where(
                DiaryEntry.mother_id == alert.mother_id, DiaryEntry.created_at > alert.created_at).limit(1))
            if written and not alert.stale:
                set_stale(session, alert, True, when, WRITTEN_NOTE)
            continue
        voice = voice_decision(session, alert.mother_id, when)
        gone = voice["low_clip_count"] == 0 or routine_epds_since(session, alert)
        if gone and not alert.stale:
            set_stale(session, alert, True, when, VOICE_STALE_NOTE)
        elif alert.stale and voice["fire"] and not gone:
            set_stale(session, alert, False, when, VOICE_BACK_NOTE)
    session.commit()


def days_silent(session, mother, today):
    """(her last diary time or None, days since then, or since discharge)."""
    last = session.scalar(select(func.max(DiaryEntry.created_at)).where(DiaryEntry.mother_id == mother.id))
    return last, (today - (last.date() if last else mother.discharge_date)).days


def check_missed_days(session, now=None):
    """One quiet MONITOR alert for a consented mother who has not written for a while."""
    when = now or utc_now()
    mothers = session.scalars(select(Mother).where(
        Mother.consent_care_team, Mother.discharge_date.is_not(None),
        or_(Mother.cohort.is_(None), Mother.cohort != COMMUNITY))).all()      # never a community mother
    for mother in mothers:
        if not 1 <= (when.date() - mother.discharge_date).days <= MISSED_LAST_DAY:
            continue
        silent = days_silent(session, mother, when.date())[1]
        if silent < SILENT_DAYS:
            continue
        # skip if one is still unclosed, or one was made in the last 7 days
        already = session.scalar(select(Alert.id).where(
            Alert.mother_id == mother.id, Alert.kind == "missed_days",
            or_(Alert.status.not_in(CLOSED), Alert.created_at > when - timedelta(days=MISSED_REPEAT_DAYS)),
        ).limit(1))
        if already is None:
            alert = raise_alert(session, mother.id, "MONITOR", source=" from missed days", kind="missed_days")
            alert.created_at = when
            session.add(AlertNote(alert_id=alert.id, by="system", note=f"No diary entry for {silent} days"))
    session.commit()


# --- reading ---

def level_order():
    return case({"EMERGENCY": 0, "REFER": 1}, value=Alert.level, else_=2)


@router.get("/alerts", dependencies=[Depends(current_staff)])
def list_alerts(status: str = "open", session: Session = Depends(get_session)):
    query = select(Alert).where(Alert.status == status).order_by(level_order(), Alert.id.desc())
    return [alert_to_dict(alert, session) for alert in session.scalars(query)]


@router.get("/alerts/escalated", dependencies=[Depends(current_staff)])
def list_escalated(session: Session = Depends(get_session)):
    escalate_overdue(session)
    query = (select(Alert).where(Alert.status == "open", Alert.escalated_at.is_not(None))
             .order_by(level_order(), Alert.created_at))
    return [alert_to_dict(alert, session) for alert in session.scalars(query)]


@router.get("/on_call_list")
def on_call_list(staff: Staff = Depends(current_staff), session: Session = Depends(get_session)):
    """In-app list only: nothing here has been sent by SMS or phone."""
    rows = session.scalars(select(OnCallListItem).where(OnCallListItem.staff_id == staff.id)
                           .order_by(OnCallListItem.id.desc()))
    return [{"id": n.id, "alert_id": n.alert_id, "created_at": stamp(n.created_at)} for n in rows]


# what a nurse sees about the SNCU stay: key shown -> column. Her age is left out.
SNCU_FACTS = {"hospital": "hospital", "preterm": "sncu_preterm", "birth_weight_g": "birth_weight_g",
              "sncu_days": "sncu_days", "delivery_type": "delivery_type",
              "delivery_complications": "delivery_complications", "baby_outcome": "baby_outcome"}


def sncu_context(mother):
    """The stored SNCU facts, or None when there are none."""
    facts = {key: getattr(mother, column) for key, column in SNCU_FACTS.items()}
    return {key: value for key, value in facts.items() if value is not None} or None


def why_flagged(alert, session):
    entry = session.get(DiaryEntry, alert.entry_id) if alert.entry_id else None
    query = select(EpdsResult).where(EpdsResult.mother_id == alert.mother_id).order_by(EpdsResult.id.desc())
    result = session.get(EpdsResult, alert.epds_id) if alert.epds_id else session.scalars(query).first()
    voice = voice_decision(session, alert.mother_id)
    why = {
        "reason": alert_to_dict(alert, session)["why_flagged"],
        "matched_phrases": entry.matched if entry else [],
        "voice_trigger": voice["fire"],
        "epds": result and {"total": result.total, "item10_points": result.item10_points,
                            "level": result.level, "provisional": result.provisional},
        "tracking_score": tracking_score(alert.mother_id, session=session)["tracking_score"],
        "mismatch": result.note if result else None,
        "statement": STATEMENT,
        "sncu": sncu_context(session.get(Mother, alert.mother_id)),
    }
    if is_voice_alert(alert):
        why["voice"] = {**voice, "clips": voice_detail(session, alert.mother_id)}
    return why


@router.get("/queue", dependencies=[Depends(current_staff)])
def queue(session: Session = Depends(get_session)):
    """Open and in-progress alerts: most serious first, then longest waiting."""
    escalate_overdue(session)
    query = (select(Alert).where(Alert.status.not_in(CLOSED))
             .order_by(level_order(), Alert.created_at, Alert.id))
    return [{**alert_to_dict(alert, session), "why_flagged": why_flagged(alert, session)}
            for alert in session.scalars(query)]


# --- acting (the name always comes from the token) ---

@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge(alert_id: int, staff: Staff = Depends(CAN_ACT), session: Session = Depends(get_session)):
    alert = find_alert(session, alert_id)
    if alert.status != "open":
        raise HTTPException(409, "Alert is already acknowledged")
    change(session, alert, status="acknowledged", acknowledged_by=staff.name, acknowledged_at=now())
    session.add(AuditLog(who=staff.name, what=f"acknowledged alert {alert_id}"))
    return saved(session, alert)


@router.post("/alerts/{alert_id}/advance")
def advance(alert_id: int, body: AdvanceIn, staff: Staff = Depends(CAN_ACT),
            session: Session = Depends(get_session)):
    alert = find_alert(session, alert_id)
    if alert.status in CLOSED:
        raise HTTPException(409, f"Alert is closed ({alert.status})")
    old, new = alert.status, STEPS[STEPS.index(alert.status) + 1]
    if body.outcome not in EARLY_OUTCOMES and body.to and body.to != new:
        raise HTTPException(409, f"Steps cannot be skipped: the next step is {new}")
    if body.outcome in EARLY_OUTCOMES:
        if old == "open":
            raise HTTPException(409, "Acknowledge the alert first")
        new = "outcome"                # she may decline or be lost at any later step
        if body.to and body.to != new:
            raise HTTPException(409, "This outcome closes the alert")
    elif (new == "outcome") != (body.outcome is not None):
        raise HTTPException(422, "helped and referred_on need an attended visit; the last step needs an outcome")
    values = {"status": new}
    if new == "acknowledged":
        values.update(acknowledged_by=staff.name, acknowledged_at=now())
    if new == "outcome":
        values["outcome"] = body.outcome
    change(session, alert, **values)
    result = f" ({body.outcome})" if body.outcome else ""
    session.add(AuditLog(who=staff.name, what=f"alert {alert_id}: {old} -> {new}{result}. Note: {body.note}"))
    session.add(AlertNote(alert_id=alert_id, by=staff.name, note=body.note))
    return saved(session, alert)


@router.post("/alerts/{alert_id}/dismiss")
def dismiss(alert_id: int, body: DismissIn, staff: Staff = Depends(require_role("doctor")),
            session: Session = Depends(get_session)):
    alert = find_alert(session, alert_id)
    if alert.status in CLOSED:
        raise HTTPException(409, f"Alert is closed ({alert.status})")
    if alert.level == "EMERGENCY" and not alert.acknowledged_by:
        raise HTTPException(409, "Acknowledge an EMERGENCY alert before dismissing it")
    change(session, alert, status="dismissed", dismissed_by=staff.name, dismiss_reason=body.reason,
           acknowledged_by=alert.acknowledged_by or staff.name,
           acknowledged_at=alert.acknowledged_at or now())
    session.add(AuditLog(who=staff.name, what=f"dismissed alert {alert_id}. Reason: {body.reason}"))
    return saved(session, alert)


@router.post("/alerts/{alert_id}/notes")
def add_note(alert_id: int, body: NoteIn, staff: Staff = Depends(current_staff),
             session: Session = Depends(get_session)):
    find_alert(session, alert_id)
    session.add(AlertNote(alert_id=alert_id, by=staff.name, note=body.note))
    session.add(AuditLog(who=staff.name, what=f"added a note to alert {alert_id}"))
    session.commit()
    return {"alert_id": alert_id, "by": staff.name, "note": body.note}


@router.get("/alerts/{alert_id}/notes", dependencies=[Depends(current_staff)])
def list_notes(alert_id: int, session: Session = Depends(get_session)):
    find_alert(session, alert_id)
    rows = session.scalars(select(AlertNote).where(AlertNote.alert_id == alert_id).order_by(AlertNote.id))
    return [{"by": n.by, "note": n.note, "created_at": stamp(n.created_at)} for n in rows]


# --- for the app ---

def her_or_staff(
    mother_id: str,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
):
    """Allow her own session token or any staff token. Reject everything else."""
    mother = credentials and session.get(MotherSession, fingerprint(credentials.credentials))
    if mother:
        if mother.mother_id != mother_id:
            raise HTTPException(403, "This token belongs to another mother")
        return
    current_staff(credentials, session)      # raises 401 if not a valid staff token


@router.get("/mother/{mother_id}/banner", dependencies=[Depends(her_or_staff)])
def banner(mother_id: str, session: Session = Depends(get_session)):
    """Active until a named person acknowledges. Kept on the server, not in the app."""
    waiting = session.scalar(select(Alert.id).where(
        Alert.mother_id == mother_id, Alert.level == "EMERGENCY", Alert.acknowledged_by.is_(None)
    ).limit(1))
    if waiting is None:
        return {"active": False, "message": None, "helplines": []}
    return {"active": True, **emergency_help()}


@router.get("/config/thresholds")
def thresholds():
    return {
        "escalate_after_minutes": config.ESCALATE_AFTER_MINUTES,    # EMERGENCY only
        "escalate_refer_hours": config.ESCALATE_REFER_HOURS,
        "demo_mode": config.DEMO_MODE,
        "epds_refer": REFER_AT,
        "epds_monitor": MONITOR_AT,
        "tracking_score_monitor": TRACKING_SCORE_MONITOR,
        "voice_low_clips": MIN_LOW_CLIPS,
        "voice_days": WINDOW_DAYS,
        "voice_min_baseline_clips": MIN_BASELINE_CLIPS,
        "voice_min_duration_s": int(MIN_DURATION_S),
        "voice_blues_gate_days": BLUES_GATE_DAYS,
    }
