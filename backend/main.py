"""The diary API."""
import asyncio
import logging
import re
import shutil
import tempfile
import time
from contextlib import asynccontextmanager, suppress
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from backend import auth, community, config, loop, mother_context, sncu, startup, voice_adapter, voice_trend
from backend.audio_io import convert_to_wav
from backend.checkin.adaptive import (SELF_HARM, TOPICS, answer_signal, covered_topics, next_questions,
                                      tracking_score)
from backend.checkin.epds import level_for, score, source
from backend.checkin.form import LANGUAGES, is_provisional, log_available_languages, public_form
from backend.checkin.mismatch import mismatch
from backend.checkin.mother_session import current_mother, her_own, require_her
from backend.checkin.schedule import next_check_in, should_ask_epds
from backend.db import (AdaptiveAnswer, Alert, AuditLog, DiaryEntry, EpdsResult, Mother, Staff, create_tables,
                        engine, get_session)
from backend.enrol import SncuFacts, enrol_mother, low_start_reasons
from backend.loop import (CLOSED, NOT_MISSED, emergency_help, raise_alert, raise_mismatch_alert, raise_monitor_alert)
from backend.safety.gate import check_text
from backend.safety.rules import combine

# text that is not empty, even after removing spaces at the ends
Filled = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DiaryIn(BaseModel):
    mother_id: Filled
    text: Filled


class EpdsIn(BaseModel):
    # no mother_id here: it comes from her session, and extra fields are refused
    model_config = ConfigDict(extra="forbid")
    lang: Literal["en", "kn"]  # which form she saw
    # the chosen option index for each of the 10 items; all 10 are required
    answers: Annotated[list[Annotated[int, Field(strict=True, ge=0, le=3)]], Field(min_length=10, max_length=10)]


class EnrolIn(SncuFacts):
    # extra fields are refused (from SncuFacts), so no name or phone number can be sent
    discharge_date: date
    low_start: bool | None = None      # left out = decided by the low-start rule
    # required: it defaults to False only so a missing value gets our own message
    consent_care_team: StrictBool = False
    consent_keep_recordings: StrictBool = False
    consent_training_use: StrictBool = False


ESCALATION_CHECK_SECONDS = 10


QUIET_CHECK_SECONDS = 60
last_quiet_check = None      # time.monotonic() of the last stale / missed-days check


def check_escalations():
    global last_quiet_check
    with Session(engine) as session:
        loop.escalate_overdue(session)
        if last_quiet_check is None or time.monotonic() - last_quiet_check >= QUIET_CHECK_SECONDS:
            last_quiet_check = time.monotonic()
            loop.run_safely(session, loop.refresh_stale_alerts)
            loop.run_safely(session, loop.check_missed_days)


async def escalation_timer():
    """Escalate overdue alerts even when nobody is looking at the screen."""
    while True:
        await asyncio.sleep(ESCALATION_CHECK_SECONDS)
        try:
            await asyncio.to_thread(check_escalations)
        except Exception:   # one failed check must not stop the timer
            logging.getLogger("uvicorn.error").exception("escalation check failed")


class AnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic: Literal[tuple(topic["name"] for topic in TOPICS)]
    # anything is accepted, so that an odd self-harm answer is never just rejected
    answer: Any


@asynccontextmanager
async def lifespan(app):
    new_database = startup.database_missing()      # ask BEFORE create_tables makes the file
    create_tables()
    startup.seed_if_new(new_database)              # demo mode only: the public demo disk is wiped on restart
    log_available_languages()
    startup.warm_up_asr()                          # only when ASR_ENABLED=1
    timer = asyncio.create_task(escalation_timer())
    yield
    timer.cancel()
    with suppress(asyncio.CancelledError):
        await timer


app = FastAPI(title="MindMom diary API", lifespan=lifespan)

# Set ALLOWED_ORIGINS to the web app's address. Unset = any website (local development only).
app.add_middleware(CORSMiddleware, allow_origins=config.allowed_origins(), allow_methods=["*"], allow_headers=["*"])


app.include_router(auth.router)
app.include_router(loop.router)
app.include_router(sncu.router)
app.include_router(community.router)
app.include_router(voice_trend.router)
app.include_router(mother_context.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/diary/entries")
def diary_entries(start: datetime, end: datetime, mother_id: str = Depends(current_mother),
                  session: Session = Depends(get_session)):
    """Return only this mother's written entries within one local-day UTC window."""
    if start.tzinfo is None or end.tzinfo is None:
        raise HTTPException(422, "Timestamps must include a timezone")
    start = start.astimezone(timezone.utc).replace(tzinfo=None)
    end = end.astimezone(timezone.utc).replace(tzinfo=None)
    if end <= start or end - start > timedelta(hours=26):
        raise HTTPException(422, "Select a window of at most 26 hours")
    entries = session.scalars(select(DiaryEntry).where(
        DiaryEntry.mother_id == mother_id,
        DiaryEntry.created_at >= start, DiaryEntry.created_at < end,
        ~DiaryEntry.id.in_(select(AdaptiveAnswer.entry_id)),
    ).order_by(DiaryEntry.created_at.desc(), DiaryEntry.id.desc())).all()
    return {"entries": [{"id": entry.id, "text": entry.text,
                         "created_at": entry.created_at.isoformat() + "Z"} for entry in entries]}


VOICE_NOTE_MARKER = re.compile(r"^Voice note \((\d{1,4}) s\)$")


@app.get("/diary/history")
def diary_history(limit: int = 200, mother_id: str = Depends(current_mother),
                  session: Session = Depends(get_session)):
    """Her own written entries, newest first, for the week strip dots and the diary history list.

    Text and time only: never a level, a matched phrase or an alert.
    """
    limit = max(1, min(limit, 400))
    entries = session.scalars(select(DiaryEntry).where(
        DiaryEntry.mother_id == mother_id,
        ~DiaryEntry.id.in_(select(AdaptiveAnswer.entry_id)),
    ).order_by(DiaryEntry.created_at.desc(), DiaryEntry.id.desc()).limit(limit)).all()
    # a voice note is only a marker entry "Voice note (42 s)": no audio, no words. Send just its length.
    out = []
    for entry in entries:
        marker = VOICE_NOTE_MARKER.match(entry.text)
        out.append({"id": entry.id, "text": "" if marker else entry.text,
                    "voice_seconds": int(marker.group(1)) if marker else None,
                    "created_at": entry.created_at.isoformat() + "Z"})
    # the days she finished a questionnaire: a time only, never a score or a level
    done = session.scalars(select(EpdsResult.created_at).where(EpdsResult.mother_id == mother_id)
                           .order_by(EpdsResult.created_at.desc())).all()
    return {"entries": out, "checkins": [stamp.isoformat() + "Z" for stamp in done]}


@app.post("/diary")
def diary_route(body: DiaryIn, token_mother: str = Depends(current_mother), session: Session = Depends(get_session)):
    require_her(token_mother, body.mother_id)
    return add_diary_entry(body, session)


# Also called directly by backend/seed_demo.py (no login there: it writes fake demo data on this computer)
def add_diary_entry(body: DiaryIn, session: Session):
    # the safety gate runs first, before anything else looks at the text
    result = check_text(body.text)
    level = combine([result["level"]])

    if session.get(Mother, body.mother_id) is None:
        session.add(Mother(id=body.mother_id))
        session.flush()
    entry = DiaryEntry(mother_id=body.mother_id, text=body.text, level=level, matched=result["matched"])
    session.add(entry)
    session.flush()  # gives entry its id

    if level in ("EMERGENCY", "REFER"):
        raise_alert(session, body.mother_id, level, entry_id=entry.id)
    elif level == "MONITOR":
        raise_monitor_alert(session, body.mother_id, entry)
    session.commit()  # entry, alert and log are saved together

    screen = {"EMERGENCY": "emergency", "REFER": "refer"}.get(level, "normal")
    response = {"entry_id": entry.id, "level": level, "matched": result["matched"], "screen": screen}
    if screen == "emergency":
        response.update(emergency_help())
    response.update(community.community_fields(session, body.mother_id, level))
    return response


# Her token and link code are shown only in this response. The app's QR code is just the link code.
@app.post("/staff/enrol")
def staff_enrol(
    body: EnrolIn,
    staff: Staff = Depends(auth.require_role("nurse", "asha", "doctor")),
    session: Session = Depends(get_session),
):
    try:
        mother_id, token = enrol_mother(session, staff.name, **body.model_dump())
        link_code = sncu.create_link_code(session, mother_id, staff.name)
    except ValueError as error:
        raise HTTPException(422, str(error))
    return {"mother_id": mother_id, "token": token, "link_code": link_code, "discharge_date": body.discharge_date,
            "low_start": session.get(Mother, mother_id).low_start,
            "low_start_reasons": low_start_reasons(body)}


@app.post("/voice")
def add_voice_clip(
    mother_id: Annotated[Filled, Form()],
    audio: Annotated[UploadFile, File()],
    source: Annotated[str, Form()] = "talk",      # "talk" or "baby" (a copy of a baby-diary message)
    recorded_at: Annotated[str | None, Form()] = None,      # DEMO ONLY (MINDMOM_DEMO=1); ignored otherwise
    listen: Annotated[bool, Form()] = False,      # true only from the Talk screen: also turn her words into text
    token_mother: str = Depends(current_mother),      # her own login token: no token, no upload
    session: Session = Depends(get_session),
):
    require_her(token_mother, mother_id)
    mother_id = token_mother      # from here on, only the id from her token is used
    if source not in ("talk", "baby"):
        raise HTTPException(400, "source must be talk or baby")
    # the upload and its wav copy live only inside this folder, which is always deleted
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"clip{Path(audio.filename or '').suffix.lower()}"
        try:
            with open(path, "wb") as f:
                shutil.copyfileobj(audio.file, f)
            wav = convert_to_wav(path, folder)
            when = voice_adapter.demo_recorded_at(mother_id, recorded_at)      # None unless demo mode
            result = voice_adapter.process_voice(session, mother_id, wav, now=when, source=source, listen=listen)
        except ValueError as error:
            raise HTTPException(400, str(error))
        except ImportError:
            raise HTTPException(503, "voice v2 is not installed yet")
        finally:
            audio.file.close()
    session.commit()
    return result


CHECKIN_ALERT_SCORE = 4


@app.get("/checkin/adaptive/{mother_id}", dependencies=[Depends(her_own)])
def adaptive_route(mother_id: str, session: Session = Depends(get_session)):
    return adaptive_checkin(mother_id, session)


# also called directly by backend/seed_demo.py
def adaptive_checkin(mother_id: str, session: Session):
    covered = covered_topics(mother_id, session=session)
    score = raise_tracking_alert(session, mother_id)
    return {
        "questions": next_questions(mother_id, session=session),
        "covered": [{"topic": topic, "signal": signal} for topic, signal in covered.items()],
        **score,
    }


def raise_tracking_alert(session, mother_id):
    """MONITOR alert when the tracking score is high. Returns the score."""
    score = tracking_score(mother_id, session=session)
    if score["tracking_score"] >= CHECKIN_ALERT_SCORE:
        latest = session.scalar(
            select(func.max(DiaryEntry.id)).where(DiaryEntry.mother_id == mother_id)
        )
        # Only ADD an alert, never change one. Skip if she already has an unclosed
        # alert (it is MONITOR or higher), or this diary entry was already alerted.
        existing = session.scalar(select(Alert.id).where(
            Alert.mother_id == mother_id,
            or_(and_(Alert.status.not_in(CLOSED), NOT_MISSED), Alert.entry_id == latest),
        ).limit(1))
        if existing is None:
            raise_alert(session, mother_id, "MONITOR", entry_id=latest, source=" from adaptive check-in")
            session.commit()
    return score


@app.post("/checkin/adaptive/{mother_id}/answer")
def answer_question(
    mother_id: str,
    body: AnswerIn,
    token_mother: str = Depends(current_mother),
    session: Session = Depends(get_session),
):
    require_her(token_mother, mother_id)
    words = "" if body.answer is None else str(body.answer)
    # the safety gate runs first on every answer, whatever the topic
    result = check_text(words)
    signal = answer_signal(body.topic, body.answer)
    self_harm = body.topic == SELF_HARM and signal == "concerning"
    level = combine([result["level"], "EMERGENCY" if self_harm else "ROUTINE"])

    entry = DiaryEntry(mother_id=mother_id, text=words, level=level, matched=result["matched"])
    session.add(entry)
    session.flush()
    session.add(AdaptiveAnswer(entry_id=entry.id, mother_id=mother_id, topic=body.topic, signal=signal))
    session.add(AuditLog(who=f"mother {mother_id}",
                         what=f"answered check-in topic '{body.topic}' (entry {entry.id}, {level})"))
    if level in ("EMERGENCY", "REFER"):
        raise_alert(session, mother_id, level, entry_id=entry.id, source=" from check-in answer")
    elif level == "MONITOR":
        raise_monitor_alert(session, mother_id, entry)
    session.commit()
    raise_tracking_alert(session, mother_id)

    screen = {"EMERGENCY": "emergency", "REFER": "refer"}.get(level, "normal")
    response = {"entry_id": entry.id, "level": level, "screen": screen}
    if screen == "emergency":
        response.update(emergency_help())
    response.update(community.community_fields(session, mother_id, level))
    return response


@app.get("/checkin/due/{mother_id}", dependencies=[Depends(her_own)])
def epds_due(mother_id: str, session: Session = Depends(get_session)):
    return {**should_ask_epds(mother_id, session=session), "next_check_in": next_check_in(mother_id, session),
            "source": source()}


@app.get("/checkin/epds/form")
def epds_form(lang: str = "en"):
    form = public_form(lang) if lang in LANGUAGES else None
    if form is None:
        reason = "validated wording pending" if lang in LANGUAGES else "unknown language"
        return JSONResponse({"available": False, "reason": reason}, status_code=404)
    return form


@app.post("/checkin/epds")
def submit_epds(
    body: EpdsIn,
    mother_id: str = Depends(current_mother),
    session: Session = Depends(get_session),
):
    result = score(body.answers)
    level = level_for(result)

    saved = EpdsResult(mother_id=mother_id, answers=body.answers, level=level, **result,
                       lang=body.lang, provisional=is_provisional(body.lang))
    session.add(saved)
    session.flush()
    saved.note = mismatch(mother_id, session=session)
    session.add(AuditLog(who="system", what=f"saved EPDS result {saved.id} ({level})"))
    if level != "ROUTINE":
        raise_alert(session, mother_id, level, epds_id=saved.id, source=" from EPDS")
    if saved.note:
        raise_mismatch_alert(session, saved)
    session.commit()

    screen = {"EMERGENCY": "emergency", "REFER": "refer"}.get(level, "normal")
    response = {"epds_id": saved.id, **result, "level": level, "screen": screen,
                "provisional": saved.provisional,
                "clinician_note": saved.note,  # do not show this on her screen
                "source": source()}
    if screen == "emergency":
        response.update(emergency_help())
    response.update(community.community_fields(session, mother_id, level))
    return response


