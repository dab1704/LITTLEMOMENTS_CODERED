"""GET /staff/mothers/{id}/voice-trend. Every clip here is SYNTHETIC: no audio, no real person."""
import json
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.db import COMMUNITY, Mother, VoiceMeasure, create_tables, get_session, make_engine, now
from backend.main import app
from backend.voice.v2.fixtures import load_demo_fixture
from helpers import staff_headers


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def client(db):
    return TestClient(app)


def add_mother(db, mother_id="m1", **changes):
    """An enrolled, consented mother with the scripted SYNTHETIC clips."""
    fields = dict(id=mother_id, discharge_date=now().date() - timedelta(days=40), enrolled_by="Demo Nurse",
                  consent_care_team=True)
    with Session(db) as session:
        session.add(Mother(**{**fields, **changes}))
        session.flush()
        for clip in load_demo_fixture()["clips"]:
            session.add(VoiceMeasure(mother_id=mother_id, recorded_at=clip["recorded_at"], duration_s=20.0,
                                     usable=clip["usable"], abstain_reason=clip.get("abstain_reason"),
                                     features=clip["features"], p_voice_concern=clip["p_voice_concern"],
                                     engine="voice_v2"))
        session.commit()


def test_staff_gets_the_trend(client, db):
    add_mother(db)
    body = client.get("/staff/mothers/m1/voice-trend", headers=staff_headers(db)).json()
    assert body["days_postpartum"] == 40 and body["days"] == 56
    assert body["clips"] and set(body["clips"][0]["features"]) == {"pitch_spread_st", "pause_share", "speech_rate", "energy_db"}
    assert set(body["baseline"]["pitch_spread_st"]) == {"median", "band_low", "band_high"}
    assert set(body["voice_decision"]) == {"fire", "reason", "low_clip_count"}
    assert isinstance(body["top_movers"], list)


def test_every_staff_role_may_see_a_consented_mother(client, db):
    add_mother(db)
    nurse = staff_headers(db, role="nurse", name="Nurse Devi")
    assert client.get("/staff/mothers/m1/voice-trend", headers=nurse).status_code == 200


def test_no_staff_login_is_refused(client, db):
    add_mother(db)
    assert client.get("/staff/mothers/m1/voice-trend").status_code == 401
    assert client.get("/staff/mothers/m1/voice-trend", headers={"Authorization": "Bearer nope"}).status_code == 401


@pytest.mark.parametrize("changes", [{"consent_care_team": False}, {"enrolled_by": None}])      # self-joined mothers are shown on the Self-joined tab
def test_staff_may_not_see_a_mother_outside_the_care_team(client, db, changes):
    add_mother(db, **changes)
    answer = client.get("/staff/mothers/m1/voice-trend", headers=staff_headers(db))
    assert answer.status_code == 404 and answer.json() == {"detail": "Mother not found"}


def test_unknown_mother_gets_the_same_answer(client, db):
    answer = client.get("/staff/mothers/nobody/voice-trend", headers=staff_headers(db))
    assert answer.status_code == 404 and answer.json() == {"detail": "Mother not found"}


def test_no_audio_path_or_transcript_fields(client, db):
    add_mother(db)
    text = json.dumps(client.get("/staff/mothers/m1/voice-trend", headers=staff_headers(db)).json()).lower()
    for word in ("audio", "path", "wav", "file", "transcript", "text"):
        assert word not in text


def test_abstained_clip_keeps_its_reason(client, db):
    add_mother(db)
    with Session(db) as session:
        session.add(VoiceMeasure(mother_id="m1", recorded_at=now() - timedelta(hours=1), duration_s=9.0,
                                 usable=False, abstain_reason="duration_under_15s", features=None,
                                 p_voice_concern=None, engine="voice_v2"))
        session.commit()
    clips = client.get("/staff/mothers/m1/voice-trend", headers=staff_headers(db)).json()["clips"]
    gap = clips[-1]
    assert gap["usable"] is False and gap["abstain_reason"] == "duration_under_15s"
    assert gap["p_voice_concern"] is None and set(gap["features"].values()) == {None}


def test_a_new_mother_has_no_baseline_yet(client, db):
    add_mother(db, mother_id="m2")
    with Session(db) as session:
        for row in session.query(VoiceMeasure).filter_by(mother_id="m2").offset(3).all():
            session.delete(row)
        session.commit()
    body = client.get("/staff/mothers/m2/voice-trend", headers=staff_headers(db)).json()
    assert body["baseline"] is None and len(body["clips"]) == 3
