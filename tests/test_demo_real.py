"""DEMO-REAL ("Day 40 story"): her diary and weekly check-ins are seeded; her voice numbers are posted afterwards.
All fake. She is a demo mother, so none of this touches a real person."""
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import backend.config
from backend.checkin.mother_session import issue_token
from backend.db import Alert, DiaryEntry, EpdsResult, Mother, VoiceMeasure, create_tables, get_session, make_engine, now
from backend.main import app
from backend.main import VOICE_NOTE_MARKER
from backend.seed_demo import REAL_MOTHER, seed_real_mother
from helpers import make_wav, staff_headers, her


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.seed_demo.REAL_VOICE_FILE", tmp_path / "no-file.json")   # behaviour without the saved file
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")      # a throwaway database, never the demo one
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with Session(engine) as session:
        seed_real_mother(session)
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


def count(db, model, **where):
    with Session(db) as session:
        query = select(func.count()).select_from(model)
        for column, value in where.items():
            query = query.where(getattr(model, column) == value)
        return session.scalar(query)


def mother_headers(db, mother_id=REAL_MOTHER):
    with Session(db) as session:
        return {"Authorization": f"Bearer {issue_token(mother_id, session)}"}


def test_she_gave_birth_40_days_ago_with_a_note_every_day(db):
    with Session(db) as session:
        mother = session.get(Mother, REAL_MOTHER)
        assert (now().date() - mother.discharge_date).days == 40 and mother.consent_care_team
        entries = session.scalars(select(DiaryEntry).order_by(DiaryEntry.created_at)).all()
    notes = [e for e in entries if not VOICE_NOTE_MARKER.match(e.text)]
    voice = [e for e in entries if VOICE_NOTE_MARKER.match(e.text)]
    assert len(notes) == 40 and len(set(e.text for e in notes)) == 40           # one a day, all different
    assert [(now().date() - e.created_at.date()).days for e in notes] == list(range(39, -1, -1))   # no gaps, real dates
    assert all(e.created_at <= now() for e in entries)
    assert len(voice) == 10 and all(20 <= int(VOICE_NOTE_MARKER.match(e.text).group(1)) <= 60 for e in voice)
    assert all(e.level == "ROUTINE" and e.matched == [] for e in entries)       # the real gate saw nothing


def test_five_mild_weekly_checkins_and_no_alerts(db):
    with Session(db) as session:
        results = session.scalars(select(EpdsResult).order_by(EpdsResult.created_at)).all()
        days = [(r.created_at.date() - session.get(Mother, REAL_MOTHER).discharge_date).days for r in results]
        assert days == [7, 14, 21, 28, 35]
        assert all(r.level == "ROUTINE" and r.item10_points == 0 for r in results)
    assert count(db, Alert) == 0


def test_no_voice_numbers_are_seeded(db):
    assert count(db, VoiceMeasure) == 0


def test_seeding_twice_changes_nothing(db):
    before = (count(db, DiaryEntry), count(db, EpdsResult), count(db, Mother))
    with Session(db) as session:
        seed_real_mother(session)
    assert (count(db, DiaryEntry), count(db, EpdsResult), count(db, Mother)) == before


def test_her_history_shows_text_time_and_voice_length_only(db):
    body = TestClient(app).get("/diary/history", headers=mother_headers(db)).json()
    assert len(body["entries"]) == 50
    assert all(set(entry) == {"id", "text", "voice_seconds", "created_at"} for entry in body["entries"])
    voice = [e for e in body["entries"] if e["voice_seconds"]]
    assert len(voice) == 10 and all(e["text"] == "" and 20 <= e["voice_seconds"] <= 60 for e in voice)
    stamps = [entry["created_at"] for entry in body["entries"]]
    assert stamps == sorted(stamps, reverse=True)                                              # newest first
    assert len(body["checkins"]) == 5                                                          # times only
    text = str(body).lower()
    assert not any(word in text for word in ("level", "matched", "alert", "score", "voice_trend", "total"))


def test_history_is_only_hers_and_needs_her_token(db):
    with Session(db) as session:
        session.add(Mother(id="other"))
        session.commit()
    client = TestClient(app)
    assert client.get("/diary/history", headers=mother_headers(db, "other")).json() == {"entries": [], "checkins": []}
    assert client.get("/diary/history").status_code == 401
    assert client.get("/diary/history", headers=staff_headers(db)).status_code == 401      # staff cannot use her route


def test_her_next_check_in_is_the_day_42_date_without_reasons_or_scores(db):
    body = TestClient(app).get(f"/checkin/due/{REAL_MOTHER}", headers=her(REAL_MOTHER)).json()
    assert body["due"] is False
    with Session(db) as session:
        start = session.get(Mother, REAL_MOTHER).discharge_date
    assert body["next_check_in"] == (start + timedelta(days=42)).isoformat()


def test_seeding_first_then_posting_works(db, tmp_path, monkeypatch):
    """The order the demo uses: seed her, then POST /voice with a past date (demo mode)."""
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    monkeypatch.setattr("backend.main.convert_to_wav", lambda path, folder: make_wav(Path(folder) / "x.wav"))
    wav = make_wav(tmp_path / "a.wav").read_bytes()
    when = (now() - timedelta(days=39)).isoformat()
    reply = TestClient(app).post("/voice", data={"mother_id": REAL_MOTHER, "recorded_at": when},
                                 files={"audio": ("a.wav", wav)}, headers=mother_headers(db))
    assert reply.status_code == 200
    assert count(db, Mother, id=REAL_MOTHER) == 1 and count(db, VoiceMeasure) == 1       # no second mother
    assert count(db, DiaryEntry) == 50                                                     # her diary is untouched


def test_another_mothers_token_gets_none_of_hers(db):
    """DEMO-REAL has 50 entries and 5 check-ins; a different mother's token must see none of them."""
    with Session(db) as session:
        session.add(Mother(id="other"))
        session.commit()
    body = TestClient(app).get("/diary/history", headers=mother_headers(db, "other")).json()
    assert body["entries"] == [] and body["checkins"] == []


def test_a_normal_mother_sees_her_own_note_and_voice_marker_only(db):
    """The day view is for every mother, not just the demo one."""
    with Session(db) as session:
        session.add(Mother(id="M-1"))
        session.add(DiaryEntry(mother_id="M-1", text="Baby slept well.", level="ROUTINE", matched=[]))
        session.add(DiaryEntry(mother_id="M-1", text="Voice note (42 s)", level="ROUTINE", matched=[]))
        session.commit()
    body = TestClient(app).get("/diary/history", headers=mother_headers(db, "M-1")).json()
    assert sorted((e["text"], e["voice_seconds"]) for e in body["entries"]) == [("", 42), ("Baby slept well.", None)]
