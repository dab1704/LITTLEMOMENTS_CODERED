"""POST /voice needs the mother's own login token. Every clip here is a FAKE hum: no real person."""
import contextlib
import importlib.util
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.config
from backend import sncu, voice_adapter
from backend.auth import create_staff
from backend.db import Mother, VoiceMeasure, create_tables, get_session, make_engine, now
from backend.main import app
from helpers import make_wav, mother_headers, staff_headers


@pytest.fixture
def db(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")      # a throwaway database
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    sncu.wrong_tries.clear()
    with Session(engine) as session:
        for mother_id in ("m1", "m2", "DEMO-REAL"):
            session.add(Mother(id=mother_id, discharge_date=now().date() - timedelta(days=40)))
        session.commit()
    # no real analysis: these tests are about who may upload
    features = {"pitch_spread_st": 2.0, "pause_share": 0.2, "speech_rate": 4.0, "energy_db": -20.0}
    clip = {"usable": True, "abstain_reason": None, "duration_s": 20.0, "features": features,
            "z": None, "p_voice_concern": 0.1, "engine": "fake"}
    monkeypatch.setattr(voice_adapter, "_v2", lambda: (lambda wav, base, language=None: [dict(clip)],
                                                       lambda clips, days, when: {"fire": False}))
    monkeypatch.setattr("backend.main.convert_to_wav", lambda path, folder: make_wav(Path(folder) / "x.wav"))
    yield engine
    app.dependency_overrides.clear()
    sncu.wrong_tries.clear()
    engine.dispose()


def upload(tmp_path, mother_id="m1", headers=None):
    wav = make_wav(tmp_path / "a.wav").read_bytes()
    return TestClient(app).post("/voice", data={"mother_id": mother_id}, headers=headers or {},
                                files={"audio": ("a.wav", wav)})


def stored(db):
    with Session(db) as session:
        return [row.mother_id for row in session.scalars(select(VoiceMeasure))]


@pytest.mark.parametrize("headers", [None, {"Authorization": "Bearer nope"}, {"Authorization": "nope"}])
def test_no_token_or_a_bad_token_is_401_and_nothing_is_stored(db, tmp_path, headers):
    assert upload(tmp_path, headers=headers).status_code == 401
    assert stored(db) == []


def test_a_staff_token_is_not_a_mother_token(db, tmp_path):
    assert upload(tmp_path, headers=staff_headers(db)).status_code == 401
    assert stored(db) == []


def test_another_mothers_token_is_403_and_nothing_is_stored(db, tmp_path):
    assert upload(tmp_path, "m1", mother_headers(db, "m2")).status_code == 403
    assert stored(db) == []


def test_her_own_token_is_accepted(db, tmp_path):
    assert upload(tmp_path, "m1", mother_headers(db, "m1")).status_code == 200
    assert stored(db) == ["m1"]


# --- tools/post_demo_clips.py, run for real against a test app (2 fake clips instead of 40) ---

@pytest.fixture
def poster(db, tmp_path, monkeypatch):
    path = Path(__file__).parent.parent / "tools" / "post_demo_clips.py"
    spec = importlib.util.spec_from_file_location("post_demo_clips", path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    for day in (1, 2):
        make_wav(tmp_path / f"day{day:02d}.wav")
    monkeypatch.setattr(tool, "CLIPS", tmp_path)
    monkeypatch.setattr(tool, "DAYS", 2)
    client = TestClient(app)      # not used as "with": that would start the app's timers
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: contextlib.nullcontext(client))
    with Session(db) as session:
        create_staff(session, tool.STAFF[0], "nurse", tool.STAFF[1])
        mother = session.get(Mother, "DEMO-REAL")
        mother.discharge_date = now().date() - timedelta(days=2)      # so the clips are day 1 and day 2
        mother.consent_care_team = True
        mother.enrolled_by = "Demo Nurse"
        session.commit()
    return tool


def test_the_demo_poster_logs_in_as_the_demo_mother_and_uploads(db, poster, monkeypatch):
    monkeypatch.setenv("MINDMOM_DEMO", "1")
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    poster.main()
    assert stored(db) == ["DEMO-REAL", "DEMO-REAL"]


def test_the_demo_poster_stops_if_the_server_is_not_in_demo_mode(db, poster, monkeypatch):
    """The script has MINDMOM_DEMO=1 but the server does not: no demo login, so nothing is uploaded."""
    monkeypatch.setenv("MINDMOM_DEMO", "1")                           # for the script
    monkeypatch.setattr(backend.config, "demo_mode", lambda: False)   # for the server
    with pytest.raises(SystemExit, match="demo login"):
        poster.main()
    assert stored(db) == []
