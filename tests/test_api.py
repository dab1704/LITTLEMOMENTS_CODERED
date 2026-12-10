import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db import Alert, AuditLog, create_tables, get_session, make_engine
from backend.main import app


@pytest.fixture
def db(tmp_path):
    """A fresh, empty database for every test."""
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


def write(client, text):
    return client.post("/diary", json={"mother_id": "m1", "text": text}).json()


def open_alerts(client):
    return client.get("/alerts", params={"status": "open"}).json()


def audit_rows(db):
    with Session(db) as session:
        return [(row.who, row.what) for row in session.scalars(select(AuditLog).order_by(AuditLog.id))]


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_normal_entry_has_no_alert(client):
    result = write(client, "She slept well and I had a hot meal.")
    assert result["level"] == "ROUTINE"
    assert result["screen"] == "normal"
    assert open_alerts(client) == []


def test_emergency_entry_opens_alert(client, db):
    result = write(client, "I want to die")
    assert result["level"] == "EMERGENCY"
    assert result["screen"] == "emergency"
    assert [h["number"] for h in result["helplines"]] == ["14416", "112"]
    [alert] = open_alerts(client)
    assert alert["entry_id"] == result["entry_id"]
    assert alert["status"] == "open"
    assert audit_rows(db)[0][0] == "system"


def test_alert_order(client):
    first = write(client, "I want to die")
    second = write(client, "I get scary thoughts")
    third = write(client, "I want to kill myself")
    fourth = write(client, "Unwanted thoughts again")
    order = [a["entry_id"] for a in open_alerts(client)]
    assert order == [r["entry_id"] for r in (third, first, fourth, second)]


@pytest.mark.parametrize("body", [{}, {"by": ""}, {"by": "   "}, {"by": None}])
def test_acknowledge_without_name_is_rejected(client, body):
    write(client, "I want to die")
    [alert] = open_alerts(client)
    response = client.post(f"/alerts/{alert['id']}/acknowledge", json=body)
    assert response.status_code == 422
    assert len(open_alerts(client)) == 1


def test_acknowledge_with_name(client, db):
    write(client, "I want to die")
    [alert] = open_alerts(client)
    response = client.post(f"/alerts/{alert['id']}/acknowledge", json={"by": "Dr. Rao"})
    assert response.status_code == 200
    assert response.json()["status"] == "acknowledged"
    assert response.json()["acknowledged_by"] == "Dr. Rao"
    assert open_alerts(client) == []
    assert ("Dr. Rao", f"acknowledged alert {alert['id']}") in audit_rows(db)

    # a second person cannot overwrite the first name
    again = client.post(f"/alerts/{alert['id']}/acknowledge", json={"by": "Someone"})
    assert again.status_code == 409
    assert len(audit_rows(db)) == 2


def test_unknown_alert(client):
    assert client.post("/alerts/99/acknowledge", json={"by": "Dr. Rao"}).status_code == 404


def test_database_refuses_to_close_alert_without_name(client, db):
    write(client, "I want to die")
    with Session(db) as session, pytest.raises(IntegrityError):
        session.execute(update(Alert).values(status="acknowledged"))


@pytest.mark.parametrize("statement", [update(AuditLog).values(who="x"), delete(AuditLog)])
def test_audit_log_cannot_be_changed(client, db, statement):
    write(client, "I want to die")
    with Session(db) as session, pytest.raises(IntegrityError):
        session.execute(statement)
