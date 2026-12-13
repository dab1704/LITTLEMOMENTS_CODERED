"""Enrolment-lite. All mothers here are fake."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

import backend.config
import backend.seed_demo
from backend.db import AuditLog, Mother, create_tables, get_session, make_engine, now
from backend.enrol import enrol_mother
from backend.main import app
from helpers import staff_headers, her

SEEDED = {"DEMO-DAY1": (1, False), "DEMO-DAY7": (7, False), "DEMO-DAY14": (14, False),
          "DEMO-DAY40": (40, False), "DEMO-LOWSTART": (10, True),
          "DEMO-READMIT": (10, True)}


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


def body(**changes):
    return {"discharge_date": str(now().date()), "consent_care_team": True, **changes}


def enrol(client, db, role="nurse", **changes):
    headers = staff_headers(db, role, f"Test {role}")
    return client.post("/staff/enrol", json=body(**changes), headers=headers)


@pytest.mark.parametrize("role", ["nurse", "asha", "doctor"])
def test_staff_can_enrol_and_her_token_works(client, db, role):
    response = enrol(client, db, role, low_start=True)
    assert response.status_code == 200
    out = response.json()
    assert set(out) == {"mother_id", "token", "discharge_date", "low_start", "low_start_reasons", "link_code"}
    assert out["mother_id"].startswith("M-") and len(out["mother_id"]) == 8
    assert out["low_start"] is True and out["discharge_date"] == str(now().date())
    headers = {"Authorization": f"Bearer {out['token']}"}
    assert client.get(f"/mother/{out['mother_id']}/banner", headers=headers).status_code == 200
    with Session(db) as session:
        mother = session.get(Mother, out["mother_id"])
        assert mother.consent_care_team and not mother.consent_keep_recordings
        assert not mother.consent_training_use and mother.consented_at
        assert mother.enrolled_by == f"Test {role}"


def test_only_nurse_asha_or_doctor_with_a_token(client, db):
    assert client.post("/staff/enrol", json=body()).status_code == 401
    assert enrol(client, db, "on_call_phc").status_code == 403


@pytest.mark.parametrize("changes", [{"consent_care_team": False}, {"consent_care_team": None}])
def test_no_care_team_consent_is_refused(client, db, changes):
    sent = {k: v for k, v in body(**changes).items() if v is not None}    # None = left out
    response = client.post("/staff/enrol", json=sent, headers=staff_headers(db, "nurse", "N"))
    assert response.status_code == 422
    assert response.json()["detail"] == "care-team consent is required to enrol"
    with Session(db) as session:
        assert session.scalars(select(Mother)).all() == []


@pytest.mark.parametrize("changes", [
    {"discharge_date": str(now().date() + timedelta(days=2))},
    {"name": "Asha Devi"},          # no personal details are accepted
    {"consent_care_team": "yes"},   # consent must be a real true / false
])
def test_bad_body_is_422(client, db, changes):
    assert enrol(client, db, **changes).status_code == 422


def test_audit_log_has_the_id_and_nothing_personal(client, db):
    mother_id = enrol(client, db).json()["mother_id"]
    with Session(db) as session:
        [row] = session.scalars(select(AuditLog).where(AuditLog.what.like("enrolled%"))).all()
        assert (row.who, row.what) == ("Test nurse", f"enrolled mother {mother_id}")


def test_an_existing_id_is_not_enrolled_again(db):
    with Session(db) as session:
        enrol_mother(session, "N", now().date(), False, True, mother_id="m1")
        with pytest.raises(ValueError):
            enrol_mother(session, "N", now().date(), False, True, mother_id="m1")


def test_old_mothers_table_gets_the_new_columns(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE mothers (id VARCHAR PRIMARY KEY, discharge_date DATE, "
                                "low_start BOOLEAN NOT NULL, created_at DATETIME NOT NULL)"))
        connection.execute(text("INSERT INTO mothers VALUES ('old', NULL, 0, '2026-12-01 10:00:00')"))
    create_tables(engine)
    create_tables(engine)               # safe to run twice
    with Session(engine) as session:
        old = session.get(Mother, "old")
        assert old.consent_care_team is False and old.consent_keep_recordings is False
        assert old.consent_training_use is False and old.consented_at is None and old.enrolled_by is None
    engine.dispose()


def seed(db, monkeypatch, times=1):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    for _ in range(times):
        with Session(db) as session:
            tokens = backend.seed_demo.seed(session)
    return tokens


def test_seeding_twice_leaves_one_of_each(db, monkeypatch):
    tokens = seed(db, monkeypatch, times=2)
    assert set(SEEDED) <= set(tokens)
    with Session(db) as session:
        for mother_id, (days, low_start) in SEEDED.items():
            mother = session.get(Mother, mother_id)
            assert (now().date() - mother.discharge_date).days == days
            assert mother.low_start is low_start and mother.enrolled_by == "Demo Nurse"
            assert mother.consent_care_team and not mother.consent_training_use
        audits = session.scalars(select(AuditLog.what).where(AuditLog.what.like("enrolled%"))).all()
        assert sorted(audits) == sorted(f"enrolled mother {m}" for m in [*SEEDED, "DEMO-SILENT", "DEMO-VOICE", "DEMO-ARC", "DEMO-REAL"])
        entries = session.execute(text("SELECT mother_id, level, text FROM diary_entries "
                                       "WHERE mother_id LIKE 'DEMO-D%' OR mother_id IN ('DEMO-LOWSTART', 'DEMO-READMIT')")).all()
        assert sorted(e.mother_id for e in entries) == sorted(SEEDED)
        assert all(e.level == "ROUTINE" and e.text.startswith("[DEMO DATA, SYNTHETIC]") for e in entries)


@pytest.mark.parametrize("mother_id, due, reason", [
    ("DEMO-DAY1", False, "not due"),
    ("DEMO-DAY7", False, "not due"),
    ("DEMO-DAY14", True, "day 14 check"),
    ("DEMO-DAY40", True, "day 14 check"),
    ("DEMO-LOWSTART", True, "day 7 check (low start)"),
])
def test_which_seeded_mothers_are_due(client, db, monkeypatch, mother_id, due, reason):
    seed(db, monkeypatch)
    out = client.get(f"/checkin/due/{mother_id}", headers=her(mother_id)).json()
    assert (out["due"], out["reason"]) == (due, reason)
