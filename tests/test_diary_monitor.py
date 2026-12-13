"""A MONITOR diary entry reaches the care-team queue, quietly."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.checkin.mother_session import issue_token
from backend.db import Alert, AuditLog, OnCallListItem, create_tables, get_session, make_engine
from backend.loop import escalate_overdue
from backend.main import app
from helpers import staff_headers, her

VAGUE = "I just can't manage anymore"          # MONITOR
VAGUE_AGAIN = "Everything is too much for me"  # MONITOR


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


def queue(client):
    return client.get("/queue").json()


def notes(client, alert_id):
    return [n["note"] for n in client.get(f"/alerts/{alert_id}/notes").json()]


def age(db, hours):
    with Session(db) as session:
        for alert in session.scalars(select(Alert)):
            alert.created_at -= timedelta(hours=hours)
        session.commit()


def test_first_monitor_entry_creates_an_open_alert(client, db):
    result = write(client, VAGUE)
    assert (result["level"], result["screen"]) == ("MONITOR", "normal")
    assert "helplines" not in result
    [alert] = queue(client)
    assert (alert["level"], alert["status"], alert["entry_id"]) == ("MONITOR", "open", result["entry_id"])
    assert alert["why_flagged"]["matched_phrases"]
    with Session(db) as session:
        assert any("MONITOR" in row.what for row in session.scalars(select(AuditLog)))


def test_second_within_24_hours_is_a_note_not_a_new_alert(client, db):
    write(client, VAGUE)
    second = write(client, VAGUE_AGAIN)
    [alert] = queue(client)
    [note] = notes(client, alert["id"])
    assert f"entry {second['entry_id']}" in note and "too much for me" in note
    with Session(db) as session:
        assert any(f"added entry {second['entry_id']}" in row.what for row in session.scalars(select(AuditLog)))


def test_new_alert_after_24_hours_or_once_it_is_not_open(client, db):
    write(client, VAGUE)
    age(db, 25)
    write(client, VAGUE_AGAIN)
    assert len(queue(client)) == 2
    for alert in queue(client):
        client.post(f"/alerts/{alert['id']}/acknowledge")
    write(client, VAGUE)
    assert len(queue(client)) == 3


def test_another_mother_gets_her_own(client, db):
    write(client, VAGUE)
    write(client, VAGUE, mother_id="m2")
    assert sorted(a["mother_id"] for a in queue(client)) == ["m1", "m2"]


@pytest.mark.parametrize("text, level", [
    ("I am scared I might drop her", "REFER"), ("I want to die", "EMERGENCY")])
def test_higher_levels_still_create_their_own_alert(client, db, text, level):
    write(client, VAGUE)
    write(client, text)
    assert [a["level"] for a in queue(client)] == [level, "MONITOR"]


def test_monitor_never_escalates_or_shows_the_banner(client, db):
    write(client, VAGUE)
    age(db, 24 * 30)
    with Session(db) as session:
        assert escalate_overdue(session) == 0
        assert session.scalars(select(OnCallListItem)).all() == []
    assert client.get("/mother/m1/banner").json()["active"] is False
    assert client.get("/alerts/escalated").json() == []


def test_monitor_alert_goes_through_the_whole_loop(client, db):
    write(client, VAGUE)
    [alert] = queue(client)
    for step in ("acknowledged", "contacted", "booked", "attended", "outcome"):
        body = {"note": f"now {step}", "to": step}
        if step == "outcome":
            body["outcome"] = "helped"
        response = client.post(f"/alerts/{alert['id']}/advance", json=body)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == step
    assert queue(client) == []


# --- free-text check-in answers ---

def answer(client, db, words, topic="sleep difficulty"):
    with Session(db) as session:
        headers = {"Authorization": f"Bearer {issue_token('m1', session)}"}
    return client.post("/checkin/adaptive/m1/answer", json={"topic": topic, "answer": words}, headers=headers)


def test_monitor_answer_creates_a_quiet_alert(client, db):
    result = answer(client, db, VAGUE).json()
    assert (result["level"], result["screen"]) == ("MONITOR", "normal")
    [alert] = queue(client)
    assert (alert["level"], alert["status"], alert["entry_id"]) == ("MONITOR", "open", result["entry_id"])
    assert alert["why_flagged"]["reason"] == "Check-in answer about sleep difficulty"
    assert client.get("/mother/m1/banner").json()["active"] is False


def test_answers_and_diary_share_one_monitor_alert(client, db):
    write(client, VAGUE)
    second = answer(client, db, VAGUE_AGAIN).json()
    third = answer(client, db, VAGUE, topic="anxiety").json()
    [alert] = queue(client)
    assert [f"entry {r['entry_id']}" in n for r, n in zip((second, third), notes(client, alert["id"]))] == [True, True]


def test_routine_answer_creates_no_alert(client, db):
    assert answer(client, db, "I slept well").json()["level"] == "ROUTINE"
    assert queue(client) == []
