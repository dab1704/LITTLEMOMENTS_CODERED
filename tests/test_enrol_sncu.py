"""SNCU discharge facts. All mothers and facts here are fake."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.db import Alert, AuditLog, Mother, create_tables, get_session, make_engine, now
from backend.enrol import enrol_mother
from backend.main import app
from helpers import staff_headers, her

FACTS = {"hospital": "Test SNCU", "sncu_preterm": False, "birth_weight_g": 2900, "sncu_days": 2,
         "delivery_type": "vaginal", "delivery_complications": False, "mother_age": 27,
         "baby_outcome": "home"}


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


def enrol(client, db, **fields):
    sent = {"discharge_date": str(now().date()), "consent_care_team": True, **fields}
    return client.post("/staff/enrol", json=sent, headers=staff_headers(db, "nurse", "N"))


@pytest.mark.parametrize("field, value", [
    ("birth_weight_g", 299), ("birth_weight_g", 6001), ("sncu_days", -1), ("sncu_days", 366),
    ("mother_age", 11), ("mother_age", 61), ("delivery_type", "water"), ("baby_outcome", "unknown"),
    ("hospital", "x" * 81), ("hospital", "   "), ("sncu_preterm", "yes"), ("address", "12 Main Road"),
])
def test_bad_value_is_422(client, db, field, value):
    assert enrol(client, db, **{field: value}).status_code == 422


@pytest.mark.parametrize("field, value", [
    ("birth_weight_g", 300), ("birth_weight_g", 6000), ("sncu_days", 0), ("sncu_days", 365),
    ("mother_age", 12), ("mother_age", 60), ("hospital", "x" * 80),
])
def test_edges_are_accepted(client, db, field, value):
    assert enrol(client, db, **{field: value}).status_code == 200


def test_facts_are_stored_and_all_optional(client, db):
    full = enrol(client, db, **FACTS).json()["mother_id"]
    empty = enrol(client, db).json()
    assert (empty["low_start"], empty["low_start_reasons"]) == (False, [])
    with Session(db) as session:
        stored = session.get(Mother, full)
        assert {name: getattr(stored, name) for name in FACTS} == FACTS
        assert session.get(Mother, empty["mother_id"]).hospital is None


@pytest.mark.parametrize("fields, rule", [
    ({"sncu_preterm": True}, "preterm"),
    ({"birth_weight_g": 1499}, "birth weight below 1500 g"),
    ({"sncu_days": 7}, "7 or more days in SNCU"),
    ({"baby_outcome": "readmitted"}, "baby readmitted"),
    ({"baby_outcome": "lost"}, "baby lost"),
])
def test_each_rule_sets_low_start(client, db, fields, rule):
    out = enrol(client, db, **fields).json()
    assert (out["low_start"], out["low_start_reasons"]) == (True, [rule])
    with Session(db) as session:
        assert session.get(Mother, out["mother_id"]).low_start is True


def test_just_outside_the_rules_is_not_low_start(client, db):
    out = enrol(client, db, birth_weight_g=1500, sncu_days=6, baby_outcome="home").json()
    assert (out["low_start"], out["low_start_reasons"]) == (False, [])


def test_all_matched_rules_are_listed(client, db):
    out = enrol(client, db, sncu_preterm=True, birth_weight_g=1200, sncu_days=18).json()
    assert out["low_start_reasons"] == ["preterm", "birth weight below 1500 g", "7 or more days in SNCU"]


@pytest.mark.parametrize("explicit, fields", [(False, {"sncu_preterm": True}), (True, {})])
def test_explicit_low_start_wins(client, db, explicit, fields):
    out = enrol(client, db, low_start=explicit, **fields).json()
    assert out["low_start"] is explicit


def test_the_function_validates_too(db):
    with Session(db) as session, pytest.raises(ValueError):
        enrol_mother(session, "N", now().date(), None, True, birth_weight_g=100)


def queue_after_diary(client, db, mother_id):
    client.post("/diary", json={"mother_id": mother_id, "text": "I want to die"}, headers=her(mother_id))
    [alert] = client.get("/queue", headers=staff_headers(db, "nurse", "N")).json()
    return alert["why_flagged"]


def test_why_flagged_shows_the_facts_without_her_age(client, db):
    mother_id = enrol(client, db, **FACTS).json()["mother_id"]
    assert queue_after_diary(client, db, mother_id)["sncu"] == {
        "hospital": "Test SNCU", "preterm": False, "birth_weight_g": 2900, "sncu_days": 2,
        "delivery_type": "vaginal", "delivery_complications": False, "baby_outcome": "home"}


def test_why_flagged_sncu_is_null_without_facts(client, db):
    mother_id = enrol(client, db, mother_age=30).json()["mother_id"]
    assert queue_after_diary(client, db, mother_id)["sncu"] is None


@pytest.mark.parametrize("outcome", ["home", "readmitted"])
def test_only_lost_raises_an_alert_at_enrolment(client, db, outcome):
    assert enrol(client, db, baby_outcome=outcome).status_code == 200
    with Session(db) as session:
        assert session.scalars(select(Alert)).all() == []


def test_enrolled_as_lost_follows_the_bereavement_rule(client, db):
    mother_id = enrol(client, db, baby_outcome="lost").json()["mother_id"]
    headers = staff_headers(db, "nurse", "N")
    path = f"/staff/mother/{mother_id}/baby-outcome"
    assert client.patch(path, json={"baby_outcome": "lost"}, headers=headers).status_code == 200
    with Session(db) as session:
        [alert] = session.scalars(select(Alert)).all()
        assert (alert.level, alert.kind, alert.status) == ("REFER", "bereavement", "open")
        assert session.get(Mother, mother_id).bereavement is True
        audits = session.scalars(select(AuditLog).where(AuditLog.what.like("bereavement%"))).all()
        assert [(a.who, a.what) for a in audits] == [("N", f"bereavement recorded for mother {mother_id}")]
        with pytest.raises(ValueError):                 # the same id cannot be enrolled twice
            enrol_mother(session, "N", now().date(), None, True, mother_id=mother_id, baby_outcome="lost")
    [item] = client.get("/queue", headers=headers).json()
    assert item["why_flagged"]["reason"].startswith("Baby outcome recorded as lost")
    asked = [q["topic"] for q in client.get(f"/checkin/adaptive/{mother_id}", headers=her(mother_id)).json()["questions"]]
    assert "thoughts of self-harm" in asked
    assert "enjoyment" not in asked and "sleep difficulty" not in asked


def test_older_mothers_table_gets_the_sncu_columns(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE mothers (id VARCHAR PRIMARY KEY, discharge_date DATE, "
                                "low_start BOOLEAN NOT NULL, created_at DATETIME NOT NULL)"))
        connection.execute(text("INSERT INTO mothers VALUES ('old', NULL, 0, '2026-12-01 10:00:00')"))
    create_tables(engine)
    create_tables(engine)
    with Session(engine) as session:
        old = session.get(Mother, "old")
        assert all(getattr(old, name) is None for name in FACTS)
    engine.dispose()
