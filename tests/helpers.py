"""Shared test helpers: staff login without the PIN screen, and a fake recording."""
import wave

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import create_staff, issue_staff_token
from backend.db import Staff

TEST_PIN = "135790"   # TEST ONLY


def staff_headers(engine, role="doctor", name="Dr. Rao"):
    with Session(engine) as session:
        staff = session.scalar(select(Staff).where(Staff.name == name))
        staff = staff or create_staff(session, name, role, TEST_PIN)
        return {"Authorization": f"Bearer {issue_staff_token(staff, session)}"}


def make_wav(path, seconds=6, rate=16000):
    """A FAKE recording: a plain 220 Hz hum."""
    t = np.arange(int(seconds * rate)) / rate
    sound = 0.3 * np.sin(2 * np.pi * 220 * t)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes((sound * 32767).astype("<i2").tobytes())
    return path
