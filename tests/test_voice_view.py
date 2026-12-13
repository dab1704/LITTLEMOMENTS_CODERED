"""What staff see about voice, and the synthetic demo mother. No real audio."""
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.config
import backend.seed_demo
from backend.db import Alert, AlertNote, Mother, VoiceMeasure, create_tables, get_session, make_engine, now
from backend.main import app
from backend.voice.v2.fixtures import load_demo_fixture
from backend.voice_view import voice_decision, voice_detail
from helpers import mother_headers, staff_headers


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


def add_fixture_mother(db, days_ago=40):
    """The scripted, SYNTHETIC clips for one mother."""
    with Session(db) as session:
        session.add(Mother(id="m1", discharge_date=now().date() - timedelta(days=days_ago)))
        session.flush()
        for clip in load_demo_fixture()["clips"]:
            session.add(VoiceMeasure(mother_id="m1", recorded_at=clip["recorded_at"], duration_s=20.0,
                                     usable=clip["usable"], features=clip["features"],
                                     p_voice_concern=clip["p_voice_concern"], engine="voice_v2"))
        session.commit()


def decision(db, mother_id="m1"):
    with Session(db) as session:
        return voice_decision(session, mother_id)


def test_no_clips_or_no_mother_does_not_fire(db):
    assert decision(db, "nobody")["fire"] is False
    with Session(db) as session:
        session.add(Mother(id="m1", discharge_date=now().date() - timedelta(days=40)))
        session.commit()
    assert decision(db)["fire"] is False


def test_fixture_mother_fires_at_day_40(db):
    add_fixture_mother(db)
    assert decision(db) == {"fire": True, "reason": "3_low_clips_in_7_days", "low_clip_count": 3}


@pytest.mark.parametrize("days", [14, 3])
def test_does_not_fire_at_day_14_or_earlier(db, days):
    add_fixture_mother(db, days_ago=days)
    assert decision(db)["fire"] is False


def test_detail_has_last_7_days_and_no_movers_without_z(db):
    add_fixture_mother(db)
    with Session(db) as session:
        clips = voice_detail(session, "m1")
    assert [c["p_voice_concern"] for c in clips] == [0.74, 0.81, 0.86]
    assert [c["top_movers"] for c in clips] == [[], [], []]
    assert set(clips[0]) == {"recorded_at", "usable", "abstain_reason", "p_voice_concern", "z", "top_movers"}


def seed(db, monkeypatch, times=1):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    for _ in range(times):
        with Session(db) as session:
            backend.seed_demo.seed(session)


def voice_alerts(db):
    with Session(db) as session:
        return session.scalars(select(Alert).where(Alert.mother_id == "DEMO-VOICE")).all()


def test_seeding_twice_leaves_one_voice_alert(db, monkeypatch):
    seed(db, monkeypatch, times=2)
    [alert] = voice_alerts(db)
    assert (alert.level, alert.entry_id, alert.epds_id) == ("MONITOR", None, None)
    with Session(db) as session:
        notes = [n.note for n in session.scalars(select(AlertNote).where(AlertNote.alert_id == alert.id))]
        assert len(session.scalars(select(VoiceMeasure).where(VoiceMeasure.mother_id == "DEMO-VOICE")).all()) == 12
    assert len(notes) == 2
    assert notes[0].startswith("[DEMO DATA, SYNTHETIC] scripted day-40 voice mother")
    assert notes[1].startswith("Voice measures that moved most: ") and "pitch_spread_st" in notes[1]


def test_queue_explains_the_seeded_voice_alert(client, db, monkeypatch):
    seed(db, monkeypatch)
    queue = client.get("/queue", headers=staff_headers(db)).json()
    [alert] = [a for a in queue if a["mother_id"] == "DEMO-VOICE"]
    why = alert["why_flagged"]
    assert why["reason"] == "Voice change vs her own baseline (pilot signal, not a diagnosis)"
    assert why["voice_trigger"] is True and why["voice"]["fire"] is True
    assert why["voice"]["low_clip_count"] == 3
    assert [set(c["z"]) for c in why["voice"]["clips"]] == [
        {"pitch_spread_st", "pause_share", "speech_rate", "energy_db"}] * 3
    assert all(c["top_movers"] and c["recorded_at"].endswith("Z") for c in why["voice"]["clips"])
    # other alert types have no "voice" key
    assert all("voice" not in a["why_flagged"] for a in queue if a["mother_id"] not in ("DEMO-VOICE", "DEMO-ARC") and a.get("kind") != "voice")


def test_thresholds_report_the_v2_values(client):
    body = client.get("/config/thresholds").json()
    wanted = {"voice_low_clips": 3, "voice_days": 7, "voice_min_baseline_clips": 5,
              "voice_min_duration_s": 15, "voice_blues_gate_days": 14}
    assert {key: body.get(key) for key in wanted} == wanted


def test_unreadable_upload_is_4xx_not_500(client, db):
    """The real v2 module, no fakes."""
    client.headers.update(mother_headers(db, "m1"))
    response = client.post("/voice", data={"mother_id": "m1"}, files={"audio": ("a.ogg", b"not audio")})
    assert response.status_code == 400
    assert client.post("/voice", data={"mother_id": "m1"}).status_code == 422


def test_no_diagnosis_words_in_voice_code():
    root = Path(__file__).parent.parent / "backend"
    files = [*(root / "voice").rglob("*.py"), root / "voice_view.py", root / "voice_adapter.py", root / "main.py"]
    for file in files:
        # the one allowed use: the v2 docstring that says never to claim it
        code = file.read_text(encoding="utf-8").replace('"detects depression"', "")
        assert "depress" not in code.lower(), file.name
