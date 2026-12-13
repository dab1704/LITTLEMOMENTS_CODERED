"""Escalation by level, early outcomes, voice alerts, banner security, on_call_list."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

import backend.config
import backend.main
import backend.seed_demo
from backend import voice_adapter
from backend.checkin.mother_session import issue_token
from backend.db import Alert, AuditLog, Mother, create_tables, get_session, make_engine, now
from backend.main import app
from helpers import make_wav, staff_headers, her

VOICE = "Voice change vs her own baseline (pilot signal, not a diagnosis)"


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


def write(client, words, mother_id="m1"):
    return client.post("/diary", json={"mother_id": mother_id, "text": words}, headers=her(mother_id)).json()


def age_alerts(db, **ago):
    with Session(db) as session:
        session.execute(update(Alert).values(created_at=now() - timedelta(**ago)))
        session.commit()


def escalated(client, doctor):
    return [a["level"] for a in client.get("/alerts/escalated", headers=doctor).json()]


def mother_headers(db, mother_id):
    with Session(db) as session:
        return {"Authorization": f"Bearer {issue_token(mother_id, session)}"}


# --- 1. escalation by level ---

def test_each_level_has_its_own_threshold(client, db, doctor, monkeypatch):
    monkeypatch.setattr(backend.config, "ESCALATE_AFTER_MINUTES", 10)
    monkeypatch.setattr(backend.config, "ESCALATE_REFER_HOURS", 24)
    write(client, "I want to die", "m1")
    write(client, "I get scary thoughts", "m2")
    write(client, "I blame myself, I feel anxious, I could not sleep and I was crying.", "m3")
    client.get("/checkin/adaptive/m3", headers=her("m3"))           # MONITOR
    age_alerts(db, minutes=11)
    assert escalated(client, doctor) == ["EMERGENCY"]
    age_alerts(db, hours=23)
    assert escalated(client, doctor) == ["EMERGENCY"]
    age_alerts(db, hours=25)
    assert escalated(client, doctor) == ["EMERGENCY", "REFER"]
    age_alerts(db, days=60)
    assert escalated(client, doctor) == ["EMERGENCY", "REFER"]      # MONITOR never


def test_both_thresholds_are_returned(client):
    body = client.get("/config/thresholds").json()
    assert body["escalate_after_minutes"] == backend.config.ESCALATE_AFTER_MINUTES
    assert body["escalate_refer_hours"] == backend.config.ESCALATE_REFER_HOURS
    assert backend.config.escalate_refer_hours({}) == 24
    assert backend.config.escalate_refer_hours({"ESCALATE_REFER_HOURS": "6"}) == 6


# --- 2. early outcomes ---

def move(client, doctor, **body):
    body.setdefault("note", "phoned her family doctor")
    return client.post("/alerts/1/advance", json=body, headers=doctor)


@pytest.mark.parametrize("outcome", ["declined", "lost_to_followup"])
@pytest.mark.parametrize("steps", [0, 1, 2, 3])   # acknowledged, contacted, booked, attended
def test_early_outcome_from_acknowledged_onwards(client, db, doctor, outcome, steps):
    write(client, "I want to die")
    client.post("/alerts/1/acknowledge", headers=doctor)
    for _ in range(steps):
        move(client, doctor)
    result = move(client, doctor, outcome=outcome)
    assert (result.json()["status"], result.json()["outcome"]) == ("outcome", outcome)
    with Session(db) as session:
        last = session.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
        assert last.who == "Dr. Rao" and outcome in last.what and "phoned" in last.what


@pytest.mark.parametrize("outcome", ["declined", "lost_to_followup"])
def test_early_outcome_not_before_acknowledged_and_needs_a_note(client, doctor, outcome):
    write(client, "I want to die")
    assert move(client, doctor, outcome=outcome).status_code == 409      # still open
    client.post("/alerts/1/acknowledge", headers=doctor)
    assert move(client, doctor, outcome=outcome, note="  ").status_code == 422


@pytest.mark.parametrize("outcome", ["helped", "referred_on"])
def test_other_outcomes_still_need_attended(client, doctor, outcome):
    write(client, "I want to die")
    client.post("/alerts/1/acknowledge", headers=doctor)
    for _ in range(2):                      # contacted, booked
        assert move(client, doctor, outcome=outcome).status_code == 422
        move(client, doctor)
    move(client, doctor)                    # attended
    assert move(client, doctor, outcome=outcome).status_code == 200


# --- 3. voice alerts ---

def fake_v2(monkeypatch, fire):
    """Replace the two v2 functions, so no real audio analysis is needed."""
    clip = {"usable": True, "abstain_reason": None, "duration_s": 20.0, "p_voice_concern": 0.9}
    monkeypatch.setattr(voice_adapter, "_v2",
                        lambda: (lambda *a, **k: clip, lambda *a: {"fire": fire}))


@pytest.fixture
def voice_fires(db, tmp_path, monkeypatch):
    """Pretend the voice trigger fired. She is past day 14, or it never would."""
    fake_v2(monkeypatch, True)
    with Session(db) as session:
        session.add(Mother(id="m1", discharge_date=now().date() - timedelta(days=30)))
        session.commit()
    return make_wav(tmp_path / "a.wav").read_bytes()


def send_clip(client, db, audio, mother_id="m1"):
    return client.post("/voice", data={"mother_id": mother_id}, files={"audio": ("a.wav", audio)},
                       headers=mother_headers(db, mother_id))


def test_voice_trigger_creates_one_alert_a_week(client, db, doctor, voice_fires):
    send_clip(client, db, voice_fires)
    send_clip(client, db, voice_fires)
    [alert] = client.get("/queue", headers=doctor).json()
    assert (alert["level"], alert["mother_id"]) == ("MONITOR", "m1")
    assert alert["why_flagged"]["reason"] == VOICE
    assert client.get("/alerts", headers=doctor).json()[0]["why_flagged"] == VOICE
    age_alerts(db, days=6)
    send_clip(client, db, voice_fires)
    assert len(client.get("/queue", headers=doctor).json()) == 1
    age_alerts(db, days=8)
    send_clip(client, db, voice_fires)
    assert len(client.get("/queue", headers=doctor).json()) == 2


def test_voice_alert_never_changes_a_higher_alert(client, db, doctor, voice_fires):
    write(client, "I want to die")
    send_clip(client, db, voice_fires)
    levels = [(a["level"], a["status"]) for a in client.get("/queue", headers=doctor).json()]
    assert levels == [("EMERGENCY", "open"), ("MONITOR", "open")]


def test_no_voice_alert_without_trigger(client, db, doctor, monkeypatch, voice_fires):
    fake_v2(monkeypatch, False)
    send_clip(client, db, voice_fires)
    assert client.get("/queue", headers=doctor).json() == []


# --- 4. banner security ---

def banner(client, headers, mother_id="m1"):
    return client.get(f"/mother/{mother_id}/banner", headers=headers)


def test_banner_for_her_or_staff_only(client, db, doctor):
    write(client, "I want to die")
    assert banner(client, mother_headers(db, "m1")).json()["active"] is True
    for role in ("doctor", "nurse", "asha", "on_call_phc"):
        assert banner(client, staff_headers(db, role, f"Test {role}")).status_code == 200
    assert banner(client, mother_headers(db, "m2")).status_code == 403
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": "Basic abc"}):
        assert banner(client, headers).status_code == 401


def test_seed_gives_demo_mothers_a_token(client, db, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    with Session(db) as session:
        tokens = backend.seed_demo.seed(session)
        assert set(tokens) == set(session.scalars(select(Mother.id)))
    headers = {"Authorization": f"Bearer {tokens['DEMO-M1']}"}
    assert banner(client, headers, "DEMO-M1").json()["active"] is True


# --- 5. on_call_list ---

def test_on_call_list_replaces_notifications(client, db, doctor):
    on_call = staff_headers(db, "on_call_phc", "On Call")
    write(client, "I want to die")
    age_alerts(db, hours=1)
    escalated(client, doctor)
    [row] = client.get("/on_call_list", headers=on_call).json()
    assert row["alert_id"] == 1
    assert client.get("/on_call_list", headers=doctor).json() == []
    assert client.get("/on_call_list").status_code == 401
    assert client.get("/notifications", headers=on_call).status_code == 404
