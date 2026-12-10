"""The diary API."""
import asyncio
import logging
import shutil
import tempfile
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend import auth, loop, voice_adapter
from backend.audio_io import convert_to_wav
from backend.checkin.adaptive import (SELF_HARM, TOPICS, answer_signal, covered_topics, next_questions,
                                      tracking_score)
from backend.checkin.epds import level_for, score, source
from backend.checkin.form import LANGUAGES, is_provisional, log_available_languages, public_form
from backend.checkin.mismatch import mismatch
from backend.checkin.mother_session import current_mother
from backend.checkin.schedule import should_ask_epds
from backend.db import AdaptiveAnswer, Alert, AuditLog, DiaryEntry, EpdsResult, Mother, VoiceClip, create_tables, engine, get_session
from backend.loop import (CLOSED, emergency_help, raise_alert, raise_mismatch_alert, raise_monitor_alert,
                          raise_voice_alert)
from backend.safety.gate import check_text
from backend.safety.rules import combine
from backend.voice.baseline import compare
from backend.voice.pitch import analyze_clip
from backend.voice.trigger import add_voice_signal, voice_trigger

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


ESCALATION_CHECK_SECONDS = 10


def check_escalations():
    with Session(engine) as session:
        loop.escalate_overdue(session)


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
    create_tables()
    log_available_languages()
    timer = asyncio.create_task(escalation_timer())
    yield
    timer.cancel()
    with suppress(asyncio.CancelledError):
        await timer


app = FastAPI(title="MindMom diary API", lifespan=lifespan)

# DEV ONLY: any website may call this API. Restrict this before real use.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


app.include_router(auth.router)
app.include_router(loop.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/diary")
def add_diary_entry(body: DiaryIn, session: Session = Depends(get_session)):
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
    return response


@app.post("/voice")
def add_voice_clip(
    mother_id: Annotated[Filled, Form()],
    audio: Annotated[UploadFile, File()],
    session: Session = Depends(get_session),
):
    # the audio lives only inside this temporary folder, which is always deleted
    with tempfile.TemporaryDirectory() as folder:
        # keep only the file ending; never trust the uploaded file name
        path = Path(folder) / f"clip{Path(audio.filename or '').suffix.lower()}"
        try:
            with open(path, "wb") as f:
                shutil.copyfileobj(audio.file, f)
            numbers = analyze_clip(path)
        except ValueError as error:
            raise HTTPException(400, str(error))
        finally:
            audio.file.close()  # also removes the web server's own copy

    if session.get(Mother, mother_id) is None:
        session.add(Mother(id=mother_id))
        session.flush()
    # compare first, so the new clip is not part of its own baseline
    comparison = None
    if numbers["ok"]:
        comparison = compare(mother_id, numbers["pitch_spread_semitones"], session)
    stored = {key: value for key, value in numbers.items() if key != "reason"}
    session.add(VoiceClip(mother_id=mother_id, comparison=comparison, **stored))
    session.flush()
    level = add_voice_signal(mother_id, "ROUTINE", session)
    if voice_trigger(mother_id, session=session):
        raise_voice_alert(session, mother_id)
    session.commit()
    return {**numbers, "comparison": comparison, "level": level}


# TEMPORARY: replaces /voice after Shreyas's PR
@app.post("/voice/v2")
def add_voice_clip_v2(
    mother_id: Annotated[Filled, Form()],
    audio: Annotated[UploadFile, File()],
    session: Session = Depends(get_session),
):
    # the upload and its wav copy live only inside this folder, which is always deleted
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"clip{Path(audio.filename or '').suffix.lower()}"
        try:
            with open(path, "wb") as f:
                shutil.copyfileobj(audio.file, f)
            wav = convert_to_wav(path, folder)
            result = voice_adapter.process_voice(session, mother_id, wav)
        except ValueError as error:
            raise HTTPException(400, str(error))
        except ImportError:
            raise HTTPException(503, "voice v2 is not installed yet")
        finally:
            audio.file.close()
    session.commit()
    return result


CHECKIN_ALERT_SCORE = 4


@app.get("/checkin/adaptive/{mother_id}")
def adaptive_checkin(mother_id: str, session: Session = Depends(get_session)):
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
            or_(Alert.status.not_in(CLOSED), Alert.entry_id == latest),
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
    if token_mother != mother_id:
        raise HTTPException(403, "This token belongs to another mother")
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
    return response


@app.get("/checkin/due/{mother_id}")
def epds_due(mother_id: str, session: Session = Depends(get_session)):
    return {**should_ask_epds(mother_id, session=session), "source": source()}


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
    return response


