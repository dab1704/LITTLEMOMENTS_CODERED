"""Staff login, closed referral loop, escalation, banner and queue."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import backend.config
import backend.seed_demo
from backend.db import Alert, AuditLog, Staff, create_tables, get_session, make_engine, now
from backend.loop import escalate_overdue
from backend.main import app
from helpers import TEST_PIN, staff_headers, her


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


@pytest.fixture
def doctor(db):
    return staff_headers(db)


@pytest.fixture
def nurse(db):
    return staff_headers(db, "nurse", "Nurse Asha")


def write(client, words, mother_id="m1"):
    return client.post("/diary", json={"mother_id": mother_id, "text": words}, headers=her(mother_id)).json()


def emergency(client, mother_id="m1"):
    write(client, "I want to die", mother_id)


def advance(client, headers, alert_id=1, **body):
    body.setdefault("note", "called her")
    return client.post(f"/alerts/{alert_id}/advance", json=body, headers=headers)


def audit(db):
    with Session(db) as session:
        return [(row.who, row.what) for row in session.scalars(select(AuditLog).order_by(AuditLog.id))]


def age_alerts(db, minutes):
    with Session(db) as session:
        session.execute(update(Alert).values(created_at=now() - timedelta(minutes=minutes)))
        session.commit()


# --- login ---

def test_login_and_wrong_pin(client, db, doctor):
    emergency(client)
    good = client.post("/staff/login", json={"name": "Dr. Rao", "pin": TEST_PIN})
    assert good.status_code == 200 and good.json()["role"] == "doctor"
    headers = {"Authorization": f"Bearer {good.json()['token']}"}
    assert client.get("/alerts", headers=headers).status_code == 200
    for body in ({"name": "Dr. Rao", "pin": "000000"}, {"name": "Nobody", "pin": TEST_PIN}):
        assert client.post("/staff/login", json=body).status_code == 401


def test_pin_is_hashed(db, doctor):
    with Session(db) as session:
        stored = session.scalars(select(Staff.pin_hash)).one()
    assert TEST_PIN not in stored and stored.startswith("$2")


def test_repeated_wrong_pins_lock_the_account(client, doctor):
    for _ in range(5):
        client.post("/staff/login", json={"name": "Dr. Rao", "pin": "000000"})
    response = client.post("/staff/login", json={"name": "Dr. Rao", "pin": TEST_PIN})
    assert response.status_code == 429


def test_old_token_stops_working(client, db, doctor):
    from backend.db import StaffSession
    with Session(db) as session:
        session.execute(update(StaffSession).values(created_at=now() - timedelta(hours=13)))
        session.commit()
    assert client.get("/alerts", headers=doctor).status_code == 401


@pytest.mark.parametrize("method, path", [
    ("get", "/alerts"), ("get", "/alerts/escalated"), ("get", "/queue"), ("get", "/on_call_list"),
    ("post", "/alerts/1/acknowledge"), ("post", "/alerts/1/advance"), ("post", "/alerts/1/dismiss"),
    ("get", "/alerts/1/notes"), ("post", "/alerts/1/notes"),
])
def test_alert_endpoints_need_a_token(client, method, path):
    assert getattr(client, method)(path).status_code == 401
    assert getattr(client, method)(path, headers={"Authorization": "Bearer wrong"}).status_code == 401


# --- roles ---

@pytest.mark.parametrize("role", ["nurse", "asha"])
def test_nurse_and_asha_can_view_and_note_only(client, db, role):
    emergency(client)
    headers = staff_headers(db, role, f"Test {role}")
    assert client.get("/queue", headers=headers).status_code == 200
    assert client.post("/alerts/1/notes", json={"note": "visited"}, headers=headers).status_code == 200
    assert client.get("/alerts/1/notes", headers=headers).json()[0]["by"] == f"Test {role}"
    assert client.post("/alerts/1/acknowledge", headers=headers).status_code == 403
    assert advance(client, headers).status_code == 403
    assert client.post("/alerts/1/dismiss", json={"reason": "x"}, headers=headers).status_code == 403


def test_on_call_can_acknowledge_but_not_dismiss(client, db):
    emergency(client)
    headers = staff_headers(db, "on_call_phc", "On Call")
    assert client.post("/alerts/1/acknowledge", headers=headers).status_code == 200
    assert client.post("/alerts/1/dismiss", json={"reason": "x"}, headers=headers).status_code == 403


def test_name_comes_from_the_token(client, db, doctor):
    emergency(client)
    response = client.post("/alerts/1/acknowledge", json={"by": "Someone Else"}, headers=doctor)
    assert response.json()["acknowledged_by"] == "Dr. Rao"
    assert ("Dr. Rao", "acknowledged alert 1") in audit(db)
    assert not any(who == "Someone Else" for who, _ in audit(db))


# --- the loop ---

def test_full_loop_in_order(client, db, doctor):
    emergency(client)
    for status in ("acknowledged", "contacted", "booked", "attended"):
        assert advance(client, doctor).json()["status"] == status
    done = advance(client, doctor, outcome="helped").json()
    assert (done["status"], done["outcome"]) == ("outcome", "helped")
    moves = [what for who, what in audit(db) if who == "Dr. Rao"]
    assert len(moves) == 5
    assert advance(client, doctor).status_code == 409           # nothing after outcome


@pytest.mark.parametrize("target", ["contacted", "booked", "attended", "outcome"])
def test_steps_cannot_be_skipped(client, doctor, target):
    emergency(client)
    assert advance(client, doctor, to=target, outcome=None).status_code == 409
    assert client.get("/alerts", headers=doctor).json()[0]["status"] == "open"


def test_outcome_rules(client, doctor):
    emergency(client)
    assert advance(client, doctor, outcome="helped").status_code == 422     # too early
    for _ in range(4):
        advance(client, doctor)
    assert advance(client, doctor).status_code == 422                       # outcome missing
    assert advance(client, doctor, outcome="cured").status_code == 422
    assert advance(client, doctor, outcome="declined", note=" ").status_code == 422
    assert advance(client, doctor, outcome="lost_to_followup").status_code == 200


@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}])
def test_dismiss_needs_a_reason(client, doctor, body):
    write(client, "I get scary thoughts")
    assert client.post("/alerts/1/dismiss", json=body, headers=doctor).status_code == 422


def test_dismiss_is_logged_with_the_reason(client, db, doctor):
    write(client, "I get scary thoughts")
    response = client.post("/alerts/1/dismiss", json={"reason": "duplicate entry"}, headers=doctor)
    assert response.json()["status"] == "dismissed"
    assert any(who == "Dr. Rao" and "duplicate entry" in what for who, what in audit(db))
    assert client.get("/queue", headers=doctor).json() == []


def test_emergency_must_be_acknowledged_before_dismissal(client, doctor):
    emergency(client)
    assert client.post("/alerts/1/dismiss", json={"reason": "x"}, headers=doctor).status_code == 409
    client.post("/alerts/1/acknowledge", headers=doctor)
    assert client.post("/alerts/1/dismiss", json={"reason": "x"}, headers=doctor).status_code == 200


# --- escalation ---

def test_escalation_after_the_threshold(client, db, doctor, monkeypatch):
    monkeypatch.setattr(backend.config, "ESCALATE_AFTER_MINUTES", 10)
    on_call = staff_headers(db, "on_call_phc", "On Call")
    emergency(client)
    age_alerts(db, 9)
    assert client.get("/alerts/escalated", headers=doctor).json() == []
    age_alerts(db, 11)
    [alert] = client.get("/alerts/escalated", headers=doctor).json()
    assert alert["escalated_at"]
    [note] = client.get("/on_call_list", headers=on_call).json()
    assert note["alert_id"] == alert["id"]
    assert client.get("/on_call_list", headers=doctor).json() == []
    with Session(db) as session:
        assert escalate_overdue(session) == 0       # only once


def test_acknowledged_alert_does_not_escalate(client, db, doctor):
    emergency(client)
    client.post("/alerts/1/acknowledge", headers=doctor)
    age_alerts(db, 60)
    assert client.get("/alerts/escalated", headers=doctor).json() == []


def test_thresholds_are_shown(client):
    body = client.get("/config/thresholds").json()
    assert body["escalate_after_minutes"] == backend.config.ESCALATE_AFTER_MINUTES
    assert (body["epds_refer"], body["epds_monitor"]) == (13, 10)


def test_demo_mode_escalates_after_one_minute():
    assert backend.config.escalate_minutes({}) == 10
    assert backend.config.escalate_minutes({"MINDMOM_DEMO": "1"}) == 1


# --- banner ---

def test_banner_stays_until_a_named_human_acknowledges(client, db, doctor):
    client.headers.update(staff_headers(db, "nurse", "Nurse Banner"))
    assert client.get("/mother/m1/banner").json()["active"] is False
    emergency(client)
    write(client, "She slept well.")       # more app use does not clear it
    for _ in range(2):                     # closing and reopening the app
        banner = TestClient(app, headers=doctor).get("/mother/m1/banner").json()
        assert banner["active"] is True and banner["message"]
        assert [h["number"] for h in banner["helplines"]] == ["14416", "112"]
    assert client.get("/mother/m2/banner").json()["active"] is False
    client.post("/alerts/1/acknowledge", headers=doctor)
    assert client.get("/mother/m1/banner").json() == {"active": False, "message": None, "helplines": []}


def test_second_emergency_keeps_banner_active(client, doctor):
    client.headers.update(doctor)
    emergency(client)
    emergency(client)
    client.post("/alerts/1/acknowledge", headers=doctor)
    assert client.get("/mother/m1/banner").json()["active"] is True


# --- queue ---

def test_queue_order_and_why_flagged(client, doctor):
    write(client, "I blame myself, I feel anxious, I could not sleep and I was crying.", "m3")
    client.get("/checkin/adaptive/m3", headers=her("m3"))
    write(client, "I get scary thoughts", "m2")
    emergency(client, "m1")
    queue = client.get("/queue", headers=doctor).json()
    assert [(a["level"], a["mother_id"]) for a in queue] == [
        ("EMERGENCY", "m1"), ("REFER", "m2"), ("MONITOR", "m3")]
    why = queue[0]["why_flagged"]
    assert why["matched_phrases"] == ["want to die"]
    assert why["voice_trigger"] is False and why["epds"] is None
    assert why["statement"] == "Screening flag, not a diagnosis"
    assert queue[2]["why_flagged"]["tracking_score"] == 4
    # in-progress alerts stay in the queue
    client.post(f"/alerts/{queue[0]['id']}/acknowledge", headers=doctor)
    assert client.get("/queue", headers=doctor).json()[0]["status"] == "acknowledged"


# --- audit log ---

@pytest.mark.parametrize("statement", [
    update(AuditLog).values(who="x"),
    delete(AuditLog),
    text("INSERT OR REPLACE INTO audit_log (id, who, what, \"when\") VALUES (1, 'x', 'x', '2026-01-01')"),
])
def test_audit_log_cannot_be_changed(client, db, statement):
    emergency(client)
    with Session(db) as session, pytest.raises(IntegrityError):
        session.execute(statement)


# --- demo data ---

def test_seed_refuses_outside_demo_mode(db, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", False)
    with Session(db) as session, pytest.raises(SystemExit):
        backend.seed_demo.seed(session)


def test_seed_creates_labelled_demo_data_once(client, db, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    for _ in range(2):
        with Session(db) as session:
            backend.seed_demo.seed(session)
    with Session(db) as session:
        staff = session.scalars(select(Staff)).all()
        assert sorted(s.role for s in staff) == ["asha", "doctor", "nurse", "on_call_phc"]
        assert all(s.name.startswith("Demo ") for s in staff)
        assert [a.level for a in session.scalars(select(Alert).order_by(Alert.id))] == [
            "EMERGENCY", "REFER", "MONITOR", "MONITOR", "MONITOR",
            "MONITOR", "MONITOR", "MONITOR", "MONITOR"]    # DEMO-VOICE, DEMO-SILENT, DEMO-ARC (two EPDS, one voice), DEMO-REAL voice
    assert "DEMO DATA, SYNTHETIC" in backend.seed_demo.LABEL
