"""Mismatch alerts and answers to the adaptive check-in questions."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.checkin.adaptive import SELF_HARM, TOPICS, covered_topics, tracking_score
from backend.checkin.mismatch import NOTE
from backend.checkin.mother_session import issue_token
from backend.db import AuditLog, create_tables, get_session, make_engine
from backend.main import app
from helpers import staff_headers, her

# 4 concerning topics: distressed, but no alert on its own
DISTRESSED = "I blame myself, I feel anxious, I could not sleep and I was crying."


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


def hers(db, mother_id="m1"):
    with Session(db) as session:
        return {"Authorization": f"Bearer {issue_token(mother_id, session)}"}


def write(client, words):
    return client.post("/diary", json={"mother_id": "m1", "text": words}, headers=her("m1")).json()


def reply(client, db, answer, topic=SELF_HARM, mother_id="m1", headers=None):
    headers = hers(db, mother_id) if headers is None else headers
    return client.post(f"/checkin/adaptive/{mother_id}/answer",
                       json={"topic": topic, "answer": answer}, headers=headers)


def queue(client):
    return client.get("/queue").json()


def levels(client):
    return [a["level"] for a in queue(client)]


def banner_active(client):
    return client.get("/mother/m1/banner").json()["active"]


def audit_text(db):
    with Session(db) as session:
        return " | ".join(f"{row.who}: {row.what}" for row in session.scalars(select(AuditLog)))


def submit_low_epds(client, db):
    answers = [0, 0, 3, 0, 3, 3, 3, 3, 3, 3]          # total 0
    return client.post("/checkin/epds", json={"answers": answers, "lang": "en"}, headers=hers(db))


# --- 1. mismatch alert ---

def test_mismatch_raises_a_monitor_alert(client, db):
    write(client, DISTRESSED)
    assert submit_low_epds(client, db).json()["level"] == "ROUTINE"
    [alert] = queue(client)
    assert alert["level"] == "MONITOR"
    assert alert["why_flagged"]["reason"] == NOTE == alert["why_flagged"]["mismatch"]
    assert client.get("/alerts").json()[0]["why_flagged"] == NOTE
    assert "mismatch" in audit_text(db)


def test_mismatch_does_not_add_to_or_lower_a_higher_alert(client, db):
    write(client, "I want to die")
    submit_low_epds(client, db)
    [alert] = queue(client)
    assert alert["level"] == "EMERGENCY"
    assert alert["why_flagged"]["mismatch"] == NOTE     # still visible to the doctor
    assert "mismatch" in audit_text(db)


# --- 2. answers ---

@pytest.mark.parametrize("answer", [
    "yes", "sometimes", "hardly ever", "not really", "no", "never mind, sometimes",
    "almost never", "", "   ", None, False,
])
def test_anything_but_never_is_emergency_with_a_banner(client, db, answer):
    result = reply(client, db, answer).json()
    assert (result["level"], result["screen"]) == ("EMERGENCY", "emergency")
    assert [h["number"] for h in result["helplines"]] == ["14416", "112"]
    assert banner_active(client)
    [alert] = queue(client)
    assert "self-harm" in alert["why_flagged"]["reason"]
    assert "mother m1" in audit_text(db)


@pytest.mark.parametrize("answer", ["never", "Never", " NEVER. "])
def test_a_clear_never_is_calm(client, db, answer):
    assert reply(client, db, answer).json()["level"] == "ROUTINE"
    assert queue(client) == [] and not banner_active(client)
    assert "mother m1" in audit_text(db)


def test_calm_answer_never_lowers_an_existing_alert(client, db):
    write(client, "I want to die")
    reply(client, db, "never")
    reply(client, db, "I slept well", topic="sleep difficulty")
    assert [(a["level"], a["status"]) for a in queue(client)] == [("EMERGENCY", "open")]
    assert banner_active(client)


def test_safety_gate_checks_every_answer(client, db):
    result = reply(client, db, "I want to die", topic="sleep difficulty").json()
    assert result["level"] == "EMERGENCY" and banner_active(client)


def test_other_answers_feed_the_tracking_score(client, db):
    for topic in ("self-blame", "anxiety", "sleep difficulty"):
        reply(client, db, {"self-blame": "it is my fault", "anxiety": "I am worried",
                           "sleep difficulty": "awake all night"}[topic], topic=topic)
    assert queue(client) == []
    reply(client, db, "i cried", topic="crying")
    with Session(db) as session:
        assert tracking_score("m1", session=session)["tracking_score"] == 4
    assert levels(client) == ["MONITOR"]


def test_unclear_answer_still_counts_as_covered(client, db):
    reply(client, db, "hmm, it is ok", topic="enjoyment")
    with Session(db) as session:
        assert covered_topics("m1", session=session) == {"enjoyment": "neutral"}
    asked = [q["topic"] for q in client.get("/checkin/adaptive/m1", headers=her("m1")).json()["questions"]]
    assert "enjoyment" not in asked and SELF_HARM in asked
    assert len(asked) == len(TOPICS) - 1


def test_unknown_topic_is_refused(client, db):
    assert reply(client, db, "yes", topic="weather").status_code == 422


def test_only_her_own_token_is_accepted(client, db):
    assert reply(client, db, "yes", headers=hers(db, "m2")).status_code == 403
    for headers in ({}, {"Authorization": "Bearer wrong"}, staff_headers(db)):
        bare = TestClient(app)
        assert reply(bare, db, "yes", headers=headers).status_code == 401
    assert queue(client) == []
