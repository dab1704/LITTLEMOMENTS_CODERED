"""The diary API."""
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import case, func, or_, select, update
from sqlalchemy.orm import Session

from backend.checkin.adaptive import covered_topics, next_questions, tracking_score
from backend.checkin.epds import level_for, score, source
from backend.checkin.form import LANGUAGES, log_available_languages, public_form
from backend.checkin.mismatch import mismatch
from backend.checkin.mother_session import current_mother
from backend.checkin.schedule import should_ask_epds
from backend.db import Alert, AuditLog, DiaryEntry, EpdsResult, Mother, VoiceClip, create_tables, get_session, now
from backend.safety.gate import check_text
from backend.safety.rules import combine
from backend.voice.baseline import compare
from backend.voice.pitch import analyze_clip
from backend.voice.trigger import add_voice_signal

# text that is not empty, even after removing spaces at the ends
Filled = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DiaryIn(BaseModel):
    mother_id: Filled
    text: Filled


class AckIn(BaseModel):
    by: Filled


class EpdsIn(BaseModel):
    # no mother_id here: it comes from her session, and extra fields are refused
    model_config = ConfigDict(extra="forbid")
    # the chosen option index for each of the 10 items; all 10 are required
    answers: Annotated[list[Annotated[int, Field(strict=True, ge=0, le=3)]], Field(min_length=10, max_length=10)]


@asynccontextmanager
async def lifespan(app):
    create_tables()
    log_available_languages()
    yield


app = FastAPI(title="MindMom diary API", lifespan=lifespan)

# DEV ONLY: any website may call this API. Restrict this before real use.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"status": "ok"}


def emergency_help():
    return {
        "message": "We're here with you. Please talk to someone now.",
        "helplines": [
            {"name": "Tele MANAS", "number": "14416"},
            {"name": "Emergency", "number": "112"},
        ],
    }


def raise_alert(session, level, entry_id=None, epds_id=None, source=""):
    """Add an alert and write it to the audit log. The caller commits."""
    alert = Alert(entry_id=entry_id, epds_id=epds_id, level=level)
    session.add(alert)
    session.flush()
    about = f"entry {entry_id}" if entry_id else f"EPDS result {epds_id}"
    what = f"created alert {alert.id} ({level}) for {about}{source}"
    session.add(AuditLog(who="system", what=what))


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
        raise_alert(session, level, entry_id=entry.id)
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
    session.commit()
    return {**numbers, "comparison": comparison, "level": level}


CHECKIN_ALERT_SCORE = 4


@app.get("/checkin/adaptive/{mother_id}")
def adaptive_checkin(mother_id: str, session: Session = Depends(get_session)):
    covered = covered_topics(mother_id, session=session)
    score = tracking_score(mother_id, session=session)
    if score["tracking_score"] >= CHECKIN_ALERT_SCORE:
        latest = session.scalar(
            select(func.max(DiaryEntry.id)).where(DiaryEntry.mother_id == mother_id)
        )
        # Only ADD an alert, never change one. Skip if she already has an open
        # alert (it is MONITOR or higher), or this diary entry was already alerted.
        existing = session.scalar(
            select(Alert.id)
            .outerjoin(DiaryEntry, DiaryEntry.id == Alert.entry_id)
            .outerjoin(EpdsResult, EpdsResult.id == Alert.epds_id)
            .where(or_(DiaryEntry.mother_id == mother_id, EpdsResult.mother_id == mother_id),
                   or_(Alert.status == "open", Alert.entry_id == latest))
        )
        if existing is None:
            raise_alert(session, "MONITOR", entry_id=latest, source=" from adaptive check-in")
            session.commit()
    return {
        "questions": next_questions(mother_id, session=session),
        "covered": [{"topic": topic, "signal": signal} for topic, signal in covered.items()],
        **score,
    }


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

    saved = EpdsResult(mother_id=mother_id, answers=body.answers, level=level, **result)
    session.add(saved)
    session.flush()
    saved.note = mismatch(mother_id, session=session)
    session.add(AuditLog(who="system", what=f"saved EPDS result {saved.id} ({level})"))
    if level != "ROUTINE":
        raise_alert(session, level, epds_id=saved.id, source=" from EPDS")
    session.commit()

    screen = {"EMERGENCY": "emergency", "REFER": "refer"}.get(level, "normal")
    response = {"epds_id": saved.id, **result, "level": level, "screen": screen,
                "clinician_note": saved.note,  # do not show this on her screen
                "source": source()}
    if screen == "emergency":
        response.update(emergency_help())
    return response


def alert_to_dict(alert, session):
    result = session.get(EpdsResult, alert.epds_id) if alert.epds_id else None
    created_at = (result or session.get(DiaryEntry, alert.entry_id)).created_at
    return {
        "epds_id": alert.epds_id,
        "note": result.note if result else None,
        "id": alert.id,
        "entry_id": alert.entry_id,
        "level": alert.level,
        "status": alert.status,
        "created_at": created_at.isoformat() + "Z",
        "acknowledged_by": alert.acknowledged_by,
        "acknowledged_at": alert.acknowledged_at and alert.acknowledged_at.isoformat() + "Z",
    }


@app.get("/alerts")
def list_alerts(status: str = "open", session: Session = Depends(get_session)):
    query = (
        select(Alert)
        .where(Alert.status == status)
        # EMERGENCY first, then REFER, then MONITOR; newest first inside each
        .order_by(case({"EMERGENCY": 0, "REFER": 1}, value=Alert.level, else_=2), Alert.id.desc())
    )
    return [alert_to_dict(alert, session) for alert in session.scalars(query)]


@app.post("/alerts/{alert_id}/acknowledge")
def acknowledge(alert_id: int, body: AckIn, session: Session = Depends(get_session)):
    alert = session.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(404, "Alert not found")
    # only an OPEN alert can change, so the first name is never overwritten
    changed = session.execute(
        update(Alert)
        .where(Alert.id == alert_id, Alert.status == "open")
        .values(status="acknowledged", acknowledged_by=body.by, acknowledged_at=now())
    )
    if changed.rowcount == 0:
        raise HTTPException(409, "Alert is already acknowledged")
    session.add(AuditLog(who=body.by, what=f"acknowledged alert {alert_id}"))
    session.commit()
    session.refresh(alert)
    return alert_to_dict(alert, session)
