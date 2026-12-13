"""The adapter for voice v2. His two functions are replaced by fakes here."""
import tempfile
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend import postpartum, voice_adapter
from backend.db import (Alert, AlertNote, Mother, VoiceMeasure, create_tables, get_session,
                        make_engine, now)
from backend.main import app
from backend.postpartum import days_postpartum
from helpers import make_wav, mother_headers

ALLOWED_KEYS = {"usable", "abstain_reason", "duration_s", "checkin_early", "heard", "reply_key"}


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


def add_mother(db, days_ago=30, mother_id="m1"):
    with Session(db) as session:
        session.add(Mother(id=mother_id, discharge_date=date.today() - timedelta(days=days_ago)))
        session.commit()


def clip(p=0.9, usable=True, **extra):
    return {"usable": usable, "abstain_reason": None if usable else "too noisy", "duration_s": 12.0,
            "features": {"pitch": 1.0} if usable else None, "z": {"pitch": -2.0} if usable else None,
            "p_voice_concern": p if usable else None, "engine": "fake",
            "top_movers": ["pitch spread", "pauses"], **extra}


def fake_v2(monkeypatch, result=None, fire=None):
    """Replace his functions. Returns what the fakes were given."""
    seen = {"baselines": [], "weeks": []}

    def analyse_clip(wav_path, baseline_clips, language=None):
        seen["baselines"].append(baseline_clips)
        return [dict(result or clip())]

    def should_voice_monitor(clips, days, when):
        seen["weeks"].append(clips)
        low = sum(1 for c in clips if c["usable"] and (c["p_voice_concern"] or 0) >= 0.5)
        return {"fire": low >= 3 if fire is None else fire}

    monkeypatch.setattr(voice_adapter, "_v2", lambda: (analyse_clip, should_voice_monitor))
    return seen


def process(db, mother_id="m1"):
    with Session(db) as session:
        result = voice_adapter.process_voice(session, mother_id, "clip.wav")
        session.commit()
    return result


def rows(db, model):
    with Session(db) as session:
        return session.scalars(select(model)).all()


def test_unusable_clip_is_stored_and_not_used_as_baseline(db, monkeypatch):
    add_mother(db)
    seen = fake_v2(monkeypatch, result=clip(usable=False))
    assert process(db) == {"usable": False, "abstain_reason": "too noisy", "duration_s": 12.0,
                           "checkin_early": False, "heard": False, "reply_key": None}
    [row] = rows(db, VoiceMeasure)
    assert (row.usable, row.abstain_reason, row.engine) == (False, "too noisy", "fake")
    process(db)
    assert seen["baselines"][-1] == []


def test_baseline_is_usable_clips_from_56_days(db, monkeypatch):
    add_mother(db)
    with Session(db) as session:
        for days, usable in ((1, True), (55, True), (57, True), (1, False)):
            session.add(VoiceMeasure(mother_id="m1", recorded_at=now() - timedelta(days=days),
                                     duration_s=9, usable=usable, features={"d": days}, engine="x"))
        session.commit()
    seen = fake_v2(monkeypatch)
    process(db)
    assert [c["features"] for c in seen["baselines"][0]] == [{"d": 55}, {"d": 1}]
    assert set(seen["baselines"][0][0]) == {"recorded_at", "usable", "features", "p_voice_concern"}


def test_three_low_clips_make_exactly_one_monitor_alert(db, monkeypatch):
    add_mother(db)
    fake_v2(monkeypatch)
    results = [process(db) for _ in range(3)]
    assert [r["checkin_early"] for r in results] == [False, False, True]
    [alert] = rows(db, Alert)
    assert (alert.level, alert.status) == ("MONITOR", "open")
    [note] = rows(db, AlertNote)
    assert note.by == "system" and "pitch spread, pauses" in note.note


def test_second_fire_within_7_days_adds_no_alert(db, monkeypatch):
    add_mother(db)
    fake_v2(monkeypatch, fire=True)
    assert process(db)["checkin_early"] and process(db)["checkin_early"]
    assert len(rows(db, Alert)) == 1
    assert len(rows(db, AlertNote)) == 2


@pytest.mark.parametrize("days", [0, 14])
def test_first_14_days_never_fire(db, monkeypatch, days):
    add_mother(db, days_ago=days)
    fake_v2(monkeypatch, fire=True)             # even if his function says yes
    assert process(db)["checkin_early"] is False
    assert rows(db, Alert) == []


def test_voice_never_creates_refer_or_emergency(db, monkeypatch):
    add_mother(db)
    fake_v2(monkeypatch, result=clip(p=1.0, level="EMERGENCY"), fire=True)
    for _ in range(5):
        process(db)
    assert {a.level for a in rows(db, Alert)} == {"MONITOR"}


def test_fire_must_be_a_clear_yes_or_no():
    assert voice_adapter._fire({"fire": False, "why": "x"}) is False
    with pytest.raises(TypeError):
        voice_adapter._fire((False, "not enough clips"))     # a tuple would look "true"


def test_days_postpartum_uses_discharge_then_created_at(caplog, monkeypatch):
    monkeypatch.setattr(postpartum, "_warned", False)     # another test may have logged it
    today = date(2026, 12, 20)
    assert days_postpartum(Mother(id="a", discharge_date=date(2026, 12, 1)), today) == 19
    fallback = Mother(id="b", created_at=now().replace(year=2026, month=12, day=10))
    assert [days_postpartum(fallback, today), days_postpartum(fallback, today)] == [10, 10]
    assert sum("created_at" in r.message for r in caplog.records) == 1


# --- POST /voice ---

def send(client, db, path):
    with open(path, "rb") as f:
        return client.post("/voice", data={"mother_id": "m1"}, files={"audio": (path.name, f)},
                           headers=mother_headers(db, "m1"))


def uploads_in(tmp_path, monkeypatch):
    folder = tmp_path / "uploads"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    return folder


def test_route_returns_no_level_or_score_and_deletes_audio(db, tmp_path, monkeypatch):
    add_mother(db)
    fake_v2(monkeypatch, fire=True)
    uploads = uploads_in(tmp_path, monkeypatch)
    response = send(TestClient(app), db, make_wav(tmp_path / "a.wav"))
    assert response.status_code == 200
    assert set(response.json()) == ALLOWED_KEYS
    assert list(uploads.iterdir()) == []
    assert len(rows(db, VoiceMeasure)) == 1      # committed


def test_audio_is_deleted_even_on_error(db, tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(voice_adapter, "_v2", lambda: (broken, broken))
    uploads = uploads_in(tmp_path, monkeypatch)
    client = TestClient(app, raise_server_exceptions=False)
    assert send(client, db, make_wav(tmp_path / "a.wav")).status_code == 500
    assert list(uploads.iterdir()) == []


def test_route_says_so_when_v2_is_not_installed(db, tmp_path, monkeypatch):
    def missing():
        raise ModuleNotFoundError("No module named 'backend.voice.v2'")

    monkeypatch.setattr(voice_adapter, "_v2", missing)
    assert send(TestClient(app), db, make_wav(tmp_path / "a.wav")).status_code == 503
