"""The diary API."""
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, StringConstraints
from sqlalchemy import case, select, update
from sqlalchemy.orm import Session

from backend.db import Alert, AuditLog, DiaryEntry, Mother, VoiceClip, create_tables, get_session, now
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


@asynccontextmanager
async def lifespan(app):
    create_tables()
    yield


app = FastAPI(title="MindMom diary API", lifespan=lifespan)

# DEV ONLY: any website may call this API. Restrict this before real use.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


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
        alert = Alert(entry_id=entry.id, level=level)
        session.add(alert)
        session.flush()
        session.add(AuditLog(who="system", what=f"created alert {alert.id} ({level}) for entry {entry.id}"))
    session.commit()  # entry, alert and log are saved together

    screen = {"EMERGENCY": "emergency", "REFER": "refer"}.get(level, "normal")
    response = {"entry_id": entry.id, "level": level, "matched": result["matched"], "screen": screen}
    if screen == "emergency":
        response["message"] = "We're here with you. Please talk to someone now."
        response["helplines"] = [
            {"name": "Tele MANAS", "number": "14416"},
            {"name": "Emergency", "number": "112"},
        ]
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


def alert_to_dict(alert, created_at):
    return {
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
        select(Alert, DiaryEntry.created_at)
        .join(DiaryEntry, DiaryEntry.id == Alert.entry_id)
        .where(Alert.status == status)
        # EMERGENCY first, then newest first
        .order_by(case((Alert.level == "EMERGENCY", 0), else_=1), Alert.id.desc())
    )
    return [alert_to_dict(alert, created_at) for alert, created_at in session.execute(query)]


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
    entry = session.get(DiaryEntry, alert.entry_id)
    return alert_to_dict(alert, entry.created_at)
