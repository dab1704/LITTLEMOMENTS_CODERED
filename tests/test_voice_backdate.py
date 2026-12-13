"""POST /voice "recorded_at": demo mode only, DEMO- mothers only, 90 days back at most, never the future.

Every clip here is a FAKE hum: no audio of a real person.
"""
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.config
from backend.db import Mother, VoiceMeasure, create_tables, get_session, make_engine, now
from backend.main import app
from helpers import mother_headers, make_wav


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")      # a throwaway database
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with Session(engine) as session:
        for mother_id in ("DEMO-T1", "real-mother"):
            session.add(Mother(id=mother_id, discharge_date=now().date() - timedelta(days=40)))
        session.commit()
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def post(db, tmp_path, monkeypatch):
    monkeypatch.setattr("backend.main.convert_to_wav", lambda path, folder: make_wav(Path(folder) / "x.wav"))
    wav = make_wav(tmp_path / "a.wav").read_bytes()

    def send(mother_id, recorded_at=None):
        data = {"mother_id": mother_id} | ({"recorded_at": recorded_at} if recorded_at is not None else {})
        return TestClient(app).post("/voice", data=data, files={"audio": ("a.wav", wav)},
                                    headers=mother_headers(db, mother_id))
    return send


def stored(db):
    with Session(db) as session:
        return [(row.mother_id, row.recorded_at) for row in session.scalars(select(VoiceMeasure))]


def iso(days_ago, hours=0):
    return (now() - timedelta(days=days_ago, hours=hours)).isoformat()


def test_demo_mode_accepts_a_valid_past_date(db, post, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    assert post("DEMO-T1", iso(25)).status_code == 200
    assert post("DEMO-T1", iso(90, hours=-1)).status_code == 200            # just inside 90 days
    (_, first), (_, second) = stored(db)
    assert abs(first - (now() - timedelta(days=25))) < timedelta(minutes=2)
    assert second < now() - timedelta(days=89)


def test_demo_mode_rejects_a_future_date(db, post, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    assert post("DEMO-T1", (now() + timedelta(hours=2)).isoformat()).status_code == 400
    assert stored(db) == []


def test_demo_mode_rejects_more_than_90_days_back_and_bad_text(db, post, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    assert post("DEMO-T1", iso(91)).status_code == 400
    assert post("DEMO-T1", "yesterday").status_code == 400
    assert stored(db) == []


def test_demo_mode_rejects_a_non_demo_mother(db, post, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    assert post("real-mother", iso(10)).status_code == 400
    assert stored(db) == []


def test_without_demo_mode_the_field_is_ignored(db, post, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", False)
    for mother_id, value in (("DEMO-T1", iso(25)), ("real-mother", iso(25)),
                             ("real-mother", (now() + timedelta(days=5)).isoformat()), ("real-mother", "not a date")):
        assert post(mother_id, value).status_code == 200                      # no error, whatever it says
    assert len(stored(db)) == 4
    assert all(abs(when - now()) < timedelta(minutes=2) for _, when in stored(db))   # all dated now


def test_no_field_means_now_in_both_modes(db, post, monkeypatch):
    for mode in (True, False):
        monkeypatch.setattr(backend.config, "DEMO_MODE", mode)
        assert post("DEMO-T1").status_code == 200
    assert all(abs(when - now()) < timedelta(minutes=2) for _, when in stored(db))
