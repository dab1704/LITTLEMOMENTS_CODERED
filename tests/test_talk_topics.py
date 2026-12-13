"""What staff see about a mother's Talk topics: counts and dates from TalkListen, nothing else."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.checkin.mother_session import issue_token
from backend.db import Alert, Mother, TalkListen, create_tables, get_session, make_engine, now
from backend.enrol import enrol_mother
from backend.main import DiaryIn, add_diary_entry, app
from backend.seed_demo import REAL_MOTHER, REAL_TALKS, seed_real_mother, seed_real_talks
from backend.talk_topics import talk_topics
from helpers import staff_headers


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with Session(engine) as session:
        enrol_mother(session, "Nurse", now().date() - timedelta(days=30), False, True, mother_id="m1")
        add_diary_entry(DiaryIn(mother_id="m1", text="I want to die"), session)      # so m1 is in the queue
        session.commit()
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


def talk(db, topic, days_ago=0, heard=True, source="talk", mother_id="m1"):
    with Session(db) as session:
        session.add(TalkListen(mother_id=mother_id, created_at=now() - timedelta(days=days_ago, minutes=1), source=source,
                               heard=heard, intent=topic if heard else None, gate_level="ROUTINE" if heard else None))
        session.commit()


def topics(db):
    with Session(db) as session:
        return talk_topics(session, "m1")


def test_counts_per_topic_total_and_latest_date(db):
    for topic in ("worried", "worried", "worried", "tired", "tired", "alone"):
        talk(db, topic)
    talk(db, "positive", days_ago=3)
    result = topics(db)
    assert result["counts"] == {"worried": 3, "tired": 2, "alone": 1, "positive": 1}
    assert result["total"] == 7 and result["days"] == 14
    assert result["latest"] == (now() - timedelta(minutes=1)).date().isoformat()


def test_only_the_last_14_days_count(db):
    talk(db, "worried", days_ago=13)
    talk(db, "tired", days_ago=15)
    talk(db, "alone", days_ago=40)
    result = topics(db)
    assert result["counts"] == {"worried": 1} and result["total"] == 1


def test_neutral_unclear_and_not_heard_are_not_topics_but_still_count_as_clips(db):
    talk(db, "neutral")
    talk(db, "unclear")
    talk(db, None, heard=False)
    talk(db, "tired")
    result = topics(db)
    assert result["counts"] == {"tired": 1} and result["total"] == 4


def test_baby_copies_and_other_mothers_are_not_counted(db):
    talk(db, "tired", source="baby")
    with Session(db) as session:
        session.add(Mother(id="m2"))
        session.commit()
    talk(db, "worried", mother_id="m2")
    assert topics(db) == {"days": 14, "counts": {}, "total": 0, "latest": None}


def test_queue_and_detail_show_it_to_staff(db):
    talk(db, "worried")
    talk(db, "worried")
    talk(db, "tired")
    staff = staff_headers(db, role="nurse", name="Nurse A")
    client = TestClient(app)
    [row] = [r for r in client.get("/queue", headers=staff).json() if r["mother_id"] == "m1"]
    assert row["talk_topics"]["counts"] == {"worried": 2, "tired": 1} and row["talk_topics"]["total"] == 3
    detail = client.get("/staff/mothers/m1/context", headers=staff).json()
    assert detail["talk_topics"] == row["talk_topics"]


def test_a_new_clip_shows_on_the_next_refresh(db):
    staff = staff_headers(db, role="nurse", name="Nurse A")
    client = TestClient(app)
    first = client.get("/staff/mothers/m1/context", headers=staff).json()["talk_topics"]
    assert first["total"] == 0
    talk(db, "alone")
    assert client.get("/staff/mothers/m1/context", headers=staff).json()["talk_topics"]["counts"] == {"alone": 1}
    [row] = [r for r in client.get("/queue", headers=staff).json() if r["mother_id"] == "m1"]
    assert row["talk_topics"]["counts"] == {"alone": 1}


def test_staff_only_and_a_mother_cannot_read_it(db):
    talk(db, "tired")
    client = TestClient(app)
    with Session(db) as session:
        mother = {"Authorization": f"Bearer {issue_token('m1', session)}"}
    for path in ("/queue", "/staff/mothers/m1/context"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=mother).status_code == 401
    # nothing a mother can call returns it
    for path in ("/diary/history", "/mother/first-name", "/mother/m1/banner"):
        assert "talk_topics" not in client.get(path, headers=mother).text


def test_no_text_in_the_responses_and_no_text_column(db):
    talk(db, "worried")
    staff = staff_headers(db, role="nurse", name="Nurse A")
    body = TestClient(app).get("/staff/mothers/m1/context", headers=staff).json()["talk_topics"]
    assert set(body) == {"days", "counts", "total", "latest"}
    assert {c.name for c in TalkListen.__table__.columns} == {"id", "mother_id", "created_at", "source", "heard", "intent", "gate_level"}


def test_topics_never_change_level_order_or_alerts(db):
    with Session(db) as session:
        before = [(a.id, a.level, a.status) for a in session.scalars(select(Alert))]
    staff = staff_headers(db, role="nurse", name="Nurse A")
    client = TestClient(app)
    order = [r["id"] for r in client.get("/queue", headers=staff).json()]
    for _ in range(5):
        talk(db, "worried")
    assert [r["id"] for r in client.get("/queue", headers=staff).json()] == order
    with Session(db) as session:
        assert [(a.id, a.level, a.status) for a in session.scalars(select(Alert))] == before


def test_demo_real_gets_about_a_dozen_talks_that_rise_toward_the_end(db):
    with Session(db) as session:
        seed_real_mother(session)
        seed_real_talks(session)
        seed_real_talks(session)                       # twice: nothing doubles
        result = talk_topics(session, REAL_MOTHER)
        rows = session.scalars(select(TalkListen).where(TalkListen.mother_id == REAL_MOTHER)).all()
    assert len(rows) == len(REAL_TALKS) == 13 and result["total"] == 13
    assert result["counts"]["worried"] == 3 and result["counts"]["tired"] == 3 and result["counts"]["alone"] == 2
    assert all(r.created_at <= now() for r in rows)
    assert not {"text", "transcript"} & {c.name for c in TalkListen.__table__.columns}
