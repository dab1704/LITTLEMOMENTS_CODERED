"""Adaptive check-in tests."""
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.checkin.adaptive import LABEL, TOPICS, covered_topics, next_questions, tracking_score
from backend.db import Alert, AuditLog, DiaryEntry, create_tables, get_session, make_engine, now
from backend.main import app
from helpers import staff_headers, her

SELF_HARM = "thoughts of self-harm"

# one entry that touches 6 topics, none of them self-harm
SIX_TOPICS = (
    "I enjoyed bathing her and I am looking forward to Sunday. "
    "I blame myself for the early birth and I feel anxious. "
    "I could not sleep and I was crying."
)
# 4 concerning topics
CONCERNING = "I blame myself, I feel anxious, I could not sleep and I was crying."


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
    return TestClient(app, headers=staff_headers(db))


def write(client, text, mother_id="m1"):
    return client.post("/diary", json={"mother_id": mother_id, "text": text}, headers=her(mother_id)).json()


def check_in(client, mother_id="m1"):
    return client.get(f"/checkin/adaptive/{mother_id}", headers=her(mother_id)).json()


def alerts(db):
    with Session(db) as session:
        return [(a.level, a.status) for a in session.scalars(select(Alert).order_by(Alert.id))]


def topics_asked(questions):
    return [q["topic"] for q in questions]


def test_there_are_10_topics_with_one_question_each():
    assert len(TOPICS) == 10
    for topic in TOPICS:
        assert topic["question"].endswith("?")
        assert topic["positive"] and topic["neutral"] and topic["concerning"]


def test_questions_and_non_english_phrases_are_marked_for_review():
    file = Path(__file__).parent.parent / "backend" / "checkin" / "topics.yaml"
    for line in file.read_text(encoding="utf-8").splitlines():
        kannada = any("ಀ" <= char <= "೿" for char in line)
        if line.strip().startswith("question:") or kannada:
            assert "REVIEW" in line, line


def test_no_diary_gets_all_10_questions(client):
    result = check_in(client, "new_mother")
    assert len(result["questions"]) == 10
    assert result["covered"] == []
    assert result["tracking_score"] == 0
    assert result["label"] == LABEL == "tracking score, not a validated score"


def test_diary_covering_6_topics_gives_4_questions(client):
    write(client, SIX_TOPICS)
    result = check_in(client)
    assert len(result["covered"]) == 6
    assert topics_asked(result["questions"]) == [
        "fear/panic", "feeling overwhelmed", "sadness", SELF_HARM]


@pytest.mark.parametrize("text", [
    "She slept well.",
    "No thoughts of hurting myself, I feel safe.",
    "I want to die",
])
def test_self_harm_is_always_asked_directly(client, text):
    write(client, text)
    [question] = [q for q in check_in(client)["questions"] if q["topic"] == SELF_HARM]
    assert question["direct"] is True


def test_concerning_diary_raises_the_score(client, db):
    write(client, "I enjoyed the morning and I slept well.")
    with Session(db) as session:
        assert tracking_score("m1", session=session)["tracking_score"] == 0
    write(client, CONCERNING)
    with Session(db) as session:
        assert tracking_score("m1", session=session) == {"tracking_score": 4, "label": LABEL}


def test_emergency_entry_counts_as_self_harm_concern(client, db):
    write(client, "I want to kill myself")
    with Session(db) as session:
        assert covered_topics("m1", session=session)[SELF_HARM] == "concerning"


@pytest.mark.parametrize("text, topic, signal", [
    ("I am not happy these days", "enjoyment", "concerning"),
    ("neend nahi aati", "sleep difficulty", "concerning"),
    ("nange tumba bhaya aagutte", "fear/panic", "concerning"),
    ("ನನಗೆ ತುಂಬಾ ಅಳು ಬರುತ್ತೆ", "crying", "concerning"),
    ("I feel calm today", "anxiety", "positive"),
    ("I fed her at night", "sleep difficulty", None),
    ("We bought a saddle", "sadness", None),
])
def test_keyword_signals(client, db, text, topic, signal):
    write(client, text)
    with Session(db) as session:
        assert covered_topics("m1", session=session).get(topic) == signal


def test_old_entries_and_other_mothers_are_ignored(client, db):
    write(client, CONCERNING)
    write(client, CONCERNING, mother_id="m2")
    with Session(db) as session:
        session.execute(update(DiaryEntry).where(DiaryEntry.mother_id == "m1")
                        .values(created_at=now() - timedelta(days=8)))
        session.commit()
        assert covered_topics("m1", session=session) == {}
        assert len(next_questions("m1", session=session)) == 10


def test_score_of_4_creates_one_monitor_alert_and_logs_it(client, db):
    write(client, CONCERNING)
    assert alerts(db) == []
    check_in(client)
    check_in(client)   # asking again does not add a second alert
    assert alerts(db) == [("MONITOR", "open")]
    with Session(db) as session:
        [row] = session.scalars(select(AuditLog)).all()
        assert "MONITOR" in row.what and "adaptive check-in" in row.what


def test_score_below_4_creates_no_alert(client, db):
    write(client, "I blame myself, I feel anxious and I could not sleep.")
    assert check_in(client)["tracking_score"] == 3
    assert alerts(db) == []


@pytest.mark.parametrize("text, level", [
    ("I want to die", "EMERGENCY"),
    ("I get scary thoughts", "REFER"),
])
def test_never_lowers_an_existing_alert(client, db, text, level):
    write(client, text)
    write(client, CONCERNING)
    assert check_in(client)["tracking_score"] >= 4
    assert alerts(db) == [(level, "open")]


def test_acknowledged_monitor_alert_is_not_repeated_for_same_diary(client, db):
    write(client, CONCERNING)
    check_in(client)
    [alert] = client.get("/alerts").json()
    client.post(f"/alerts/{alert['id']}/acknowledge")
    check_in(client)
    assert alerts(db) == [("MONITOR", "acknowledged")]


def test_refer_is_listed_above_a_newer_monitor(client):
    write(client, "I get scary thoughts", mother_id="m2")
    write(client, CONCERNING)
    check_in(client)
    assert [a["level"] for a in client.get("/alerts").json()] == ["REFER", "MONITOR"]
