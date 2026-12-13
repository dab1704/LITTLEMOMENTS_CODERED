"""GET /staff/mothers/{id}/context: only what she answered, only for staff who may see her. All fake."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import COMMUNITY, Alert, Mother, create_tables, get_session, make_engine, now
from backend.main import app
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


def add_mother(db, mother_id="m1", **changes):
    fields = dict(id=mother_id, discharge_date=now().date() - timedelta(days=12), enrolled_by="Demo Nurse",
                  consent_care_team=True)
    with Session(db) as session:
        session.add(Mother(**{**fields, **changes}))
        session.commit()


def get(db, mother_id="m1"):
    return TestClient(app).get(f"/staff/mothers/{mother_id}/context", headers=staff_headers(db))


def test_staff_get_only_the_answered_fields(db):
    add_mother(db, age_band="30_34", baby_location="sncu")
    body = get(db).json()
    assert [f["field"] for f in body["shared_by_her"]] == ["age_band", "baby_location"]
    assert body["shared_by_her"][1]["text"] == "Baby: in special care (SNCU)"
    assert all(f["self_reported"] is True for f in body["shared_by_her"])
    assert body["days_since_delivery"] == 12


def test_blanks_and_prefer_not_to_say_are_left_out(db):
    add_mother(db)
    assert get(db).json()["shared_by_her"] == []
    add_mother(db, "m2", first_baby="", home_help="prefer_not")      # never stored by the app, but still omitted
    assert get(db, "m2").json()["shared_by_her"] == []


def test_staff_entered_facts_are_kept_separate(db):
    add_mother(db, hospital="DEMO SNCU", birth_weight_g=2500, baby_location="home")
    body = get(db).json()
    assert body["entered_by_staff"]["hospital"] == "DEMO SNCU"
    assert [f["field"] for f in body["shared_by_her"]] == ["baby_location"]      # hers, not overwritten


@pytest.mark.parametrize("changes", [{"enrolled_by": None}, {"consent_care_team": False}])      # a self-joined mother is now shown, labelled
def test_refused_mothers_get_the_same_404(db, changes):
    add_mother(db, age_band="25_29", **changes)
    answer = get(db)
    assert answer.status_code == 404 and answer.json() == {"detail": "Mother not found"}


def test_unknown_mother_404_and_no_login_401(db):
    assert get(db, "nobody").status_code == 404
    add_mother(db)
    client = TestClient(app)
    assert client.get("/staff/mothers/m1/context").status_code == 401
    assert client.get("/staff/mothers/m1/context", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_nothing_private_is_sent(db):
    add_mother(db, age_band="25_29", first_baby="yes", baby_location="home", home_help="family")
    text = get(db).text.lower()
    for word in ("audio", "path", "score", "token", "name", "uri", "file"):
        assert word not in text


def test_reading_context_changes_no_alert(db):
    add_mother(db, age_band="25_29")
    with Session(db) as session:
        before = list(session.scalars(select(Alert.id)))
    get(db)
    with Session(db) as session:
        assert list(session.scalars(select(Alert.id))) == before


def test_the_fields_never_change_the_voice_monitor(db):
    from backend.voice_view import voice_decision
    add_mother(db, "a")
    add_mother(db, "b", age_band="under_18", first_baby="yes", baby_location="sncu", home_help="alone")
    with Session(db) as session:
        assert voice_decision(session, "a", now()) == voice_decision(session, "b", now())


def test_demo_seeding_fills_the_answers_once(db):
    from backend.seed_demo import ARC_MOTHER, VOICE_MOTHER, seed_arc_mother, seed_context_answers, seed_voice_mother
    with Session(db) as session:
        seed_voice_mother(session)
        seed_arc_mother(session)
        session.commit()
        levels = sorted((a.mother_id, a.level) for a in session.scalars(select(Alert)))
        seed_context_answers(session)
        seed_context_answers(session)
        assert sorted((a.mother_id, a.level) for a in session.scalars(select(Alert))) == levels
        assert session.get(Mother, VOICE_MOTHER).baby_location == "sncu"
        assert session.get(Mother, ARC_MOTHER).first_baby == "no"
    assert get(db, VOICE_MOTHER).json()["shared_by_her"][2]["text"] == "Baby: in special care (SNCU)"
