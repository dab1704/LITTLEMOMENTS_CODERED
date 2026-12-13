"""Things done once when the server starts: seed a new demo database and load the speech model."""
import logging
import os
from pathlib import Path

from sqlalchemy.orm import Session

from backend import config
from backend.asr import transcribe
from backend.db import engine

log = logging.getLogger("uvicorn.error")


def database_missing(path=engine.url.database):
    """True if the SQLite file does not exist yet. Call this BEFORE create_tables()."""
    return bool(path) and path != ":memory:" and not Path(path).exists()


def seed_if_new(was_missing):
    """Demo mode only: fill a brand-new database with the DEMO / SYNTHETIC staff and mothers."""
    if not (was_missing and config.DEMO_MODE):
        return
    from backend import seed_demo      # imported here: seed_demo imports main, and main imports this file
    with Session(engine) as session:
        seed_demo.seed(session)        # the returned login tokens are deliberately not printed


def warm_up_asr():
    """Load Shruti now, so the first mother does not wait. If it cannot load, run without it."""
    if os.getenv("ASR_ENABLED", "0") != "1":
        return
    if not transcribe.warm_up():
        os.environ["ASR_ENABLED"] = "0"
        log.warning("Shruti could not be loaded: speech-to-text is off. Everything else works.")
