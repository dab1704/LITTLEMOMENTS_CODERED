"""Talk and baby-diary voice clips are two separate streams. Every clip here is SYNTHETIC: no audio, no real person."""
import json
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend import voice_adapter
from backend.db import (Alert, AlertNote, Mother, VoiceMeasure, create_tables, ensure_columns, get_session,
                        make_engine, now)
from backend.main import app
from backend.voice_view import voice_decision
from helpers import mother_headers, make_wav, staff_headers


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")      # a throwaway database
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


def add_mother(db, days_ago=30):
    with Session(db) as session:
        session.add(Mother(id="m1", discharge_date=date.today() - timedelta(days=days_ago),
                           enrolled_by="Demo Nurse", consent_care_team=True))
        session.commit()


def add_rows(db, source, count, p=0.9, usable=True, hours_ago=1):
    with Session(db) as session:
        for i in range(count):
            session.add(VoiceMeasure(mother_id="m1", recorded_at=now() - timedelta(hours=hours_ago + i), duration_s=20,
                                     usable=usable, abstain_reason=None if usable else "duration_under_15s",
                                     features={"marker": source} if usable else None,
                                     p_voice_concern=p if usable else None, engine="x", source=source))
        session.commit()


def fake_v2(monkeypatch, p=0.9):
    """Fake analyse_clip and should_voice_monitor. Records what each was given."""
    seen = {"baselines": [], "histories": []}

    def analyse_clip(wav_path, baseline_clips, language=None):
        seen["baselines"].append(baseline_clips)
        return [{"usable": True, "abstain_reason": None, "duration_s": 20.0, "features": {"marker": "new"},
                 "z": {"pitch_spread_st": -2.0}, "p_voice_concern": p, "engine": "fake", "top_movers": ["pitch spread"]}]

    def should_voice_monitor(clips, days, when):
        seen["histories"].append(clips)
        return {"fire": sum(1 for c in clips if c["usable"] and (c["p_voice_concern"] or 0) >= 0.6) >= 3}

    monkeypatch.setattr(voice_adapter, "_v2", lambda: (analyse_clip, should_voice_monitor))
    return seen


def process(db, source="talk"):
    with Session(db) as session:
        result = voice_adapter.process_voice(session, "m1", "clip.wav", source=source)
        session.commit()
    return result


def all_rows(db, model=VoiceMeasure):
    with Session(db) as session:
        return session.scalars(select(model)).all()


def test_talk_clips_never_enter_the_baby_baseline_and_the_reverse(db, monkeypatch):
    add_mother(db)
    add_rows(db, "talk", 2)
    add_rows(db, "baby", 3)
    seen = fake_v2(monkeypatch, p=0.1)
    process(db, "baby")
    process(db, "talk")
    assert {c["features"]["marker"] for c in seen["baselines"][0]} == {"baby"} and len(seen["baselines"][0]) == 3
    assert {c["features"]["marker"] for c in seen["baselines"][1]} == {"talk"} and len(seen["baselines"][1]) == 2


def test_the_three_low_clips_check_never_mixes_sources(db, monkeypatch):
    add_mother(db)
    add_rows(db, "talk", 2)          # two low talk clips + one low baby clip = 3, but not in one stream
    fake_v2(monkeypatch)
    assert process(db, "baby")["checkin_early"] is False
    assert all_rows(db, Alert) == []


def test_an_alert_can_come_from_the_baby_stream_alone(db, monkeypatch):
    add_mother(db)
    add_rows(db, "baby", 2)
    fake_v2(monkeypatch)
    assert process(db, "baby")["checkin_early"] is True
    [alert] = all_rows(db, Alert)
    assert (alert.level, alert.status) == ("MONITOR", "open")
    [note] = all_rows(db, AlertNote)
    assert "baby diary" in note.note and "Talk" not in note.note


def test_a_talk_alert_names_talk_as_its_source(db, monkeypatch):
    add_mother(db)
    add_rows(db, "talk", 2)
    fake_v2(monkeypatch)
    process(db, "talk")
    assert "Source: Talk" in all_rows(db, AlertNote)[0].note


def test_abstained_clips_never_count_as_low(db):
    add_mother(db)
    add_rows(db, "baby", 5, p=0.1, hours_ago=30)                  # her baseline: five usable, none low
    add_rows(db, "baby", 4, usable=False, hours_ago=1)            # short clips: abstained
    with Session(db) as session:
        for row in session.scalars(select(VoiceMeasure).where(VoiceMeasure.usable.is_(False))):
            row.p_voice_concern = 0.99                              # even a stray high p must not count
        session.commit()
        decision = voice_decision(session, "m1", source="baby")
    assert decision["fire"] is False and decision["low_clip_count"] == 0


def test_rows_with_no_source_count_as_talk(db):
    add_mother(db)
    add_rows(db, "talk", 3)
    with Session(db) as session:
        session.execute(text("UPDATE voice_measures SET source = NULL"))
        session.commit()
        assert voice_decision(session, "m1", source="talk")["low_clip_count"] == 3
        assert voice_decision(session, "m1", source="baby")["low_clip_count"] == 0


def test_an_old_database_gets_the_column_and_old_rows_are_talk(db):
    add_mother(db)
    add_rows(db, "talk", 1)
    with db.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE voice_measures DROP COLUMN source")
    ensure_columns(db)
    assert [row.source for row in all_rows(db)] == ["talk"]


def test_voice_endpoint_default_is_talk_and_baby_is_kept(db, monkeypatch, tmp_path):
    add_mother(db)
    fake_v2(monkeypatch, p=0.1)
    monkeypatch.setattr("backend.main.convert_to_wav", lambda path, folder: make_wav(Path(folder) / "x.wav"))
    client = TestClient(app)
    client.headers.update(mother_headers(db, "m1"))
    wav = make_wav(tmp_path / "a.wav").read_bytes()
    assert client.post("/voice", data={"mother_id": "m1"}, files={"audio": ("a.wav", wav)}).status_code == 200
    assert client.post("/voice", data={"mother_id": "m1", "source": "baby"}, files={"audio": ("a.wav", wav)}).status_code == 200
    assert [row.source for row in all_rows(db)] == ["talk", "baby"]


@pytest.mark.parametrize("bad", ["singing", "TALK", "baby diary", "talk,baby"])
def test_an_invalid_source_is_rejected_and_nothing_is_stored(db, tmp_path, bad):
    add_mother(db)
    wav = make_wav(tmp_path / "a.wav").read_bytes()
    reply = TestClient(app).post("/voice", data={"mother_id": "m1", "source": bad}, files={"audio": ("a.wav", wav)},
                                 headers=mother_headers(db, "m1"))
    assert reply.status_code == 400 and all_rows(db) == []


def trend(db, query=""):
    return TestClient(app).get(f"/staff/mothers/m1/voice-trend{query}", headers=staff_headers(db))


def test_trend_returns_source_and_postpartum_day_for_each_clip(db):
    add_mother(db, days_ago=40)
    add_rows(db, "talk", 2)
    add_rows(db, "baby", 3, hours_ago=5)
    body = trend(db, "?source=baby").json()
    assert body["source"] == "baby" and body["clip_counts"] == {"talk": 2, "baby": 3}
    assert len(body["clips"]) == 3 and {c["source"] for c in body["clips"]} == {"baby"}
    discharge = date.today() - timedelta(days=40)
    assert all(c["days_postpartum"] == (date.fromisoformat(c["recorded_at"][:10]) - discharge).days for c in body["clips"])
    assert all(38 <= c["days_postpartum"] <= 41 for c in body["clips"])
    assert {c["source"] for c in trend(db).json()["clips"]} == {"talk"}      # the default is talk


def test_trend_rejects_an_invalid_source_and_has_no_audio_fields(db):
    add_mother(db)
    add_rows(db, "baby", 2)
    assert trend(db, "?source=singing").status_code == 400
    words = json.dumps(trend(db, "?source=baby").json()).lower()
    for word in ("audio", "path", "wav", "file", "transcript", "text"):
        assert word not in words


def test_singing_makes_no_network_request():
    """The app's baby-copy helper, run with node and a fake sender: singing never calls the sender."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    source = (Path(__file__).parent.parent / "frontend" / "src" / "baby-copy.js").read_text(encoding="utf-8")
    script = ("const f=new Function(process.argv[1].replace(/^export /gm,'')+';return sendBabyCopy;')();"
              "(async()=>{const calls=[];const ok=async(...a)=>{calls.push(a)};const bad=async()=>{throw new Error('offline')};"
              "const r={singing:await f(ok,'m1','file://a.m4a','singing','tok'),other:await f(ok,'m1','file://a.m4a',undefined),"
              "talking:await f(ok,'m1','file://a.m4a','talking','tok'),failed:await f(bad,'m1','file://a.m4a','talking')};"
              "console.log(JSON.stringify({r,calls}))})()")
    out = json.loads(subprocess.run([node, "-e", script, source], capture_output=True, text=True, check=True).stdout)
    assert out["r"] == {"singing": False, "other": False, "talking": True, "failed": False}
    assert out["calls"] == [["m1", "file://a.m4a", False, "baby", False, "tok"]]
