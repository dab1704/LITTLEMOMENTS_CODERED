"""SNCU-side backend: link codes, cohort list, baby outcome, summary. All data is fake."""
import ast
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

import backend.config
import backend.seed_demo
from backend import loop, sncu
from backend.db import (Alert, AuditLog, EpdsResult, LinkCode, Mother, create_tables, get_session,
                        make_engine, now)
from backend.main import app
from helpers import staff_headers, her

GENERIC = "That code is not valid. Ask your care team for a new one."
REASON = "Baby outcome recorded as lost: clinician contact recommended (team rule, not validated)"
SELF_HARM = "thoughts of self-harm"


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    sncu.wrong_tries.clear()
    yield engine
    app.dependency_overrides.clear()
    sncu.wrong_tries.clear()
    engine.dispose()


@pytest.fixture
def client(db):
    return TestClient(app)


@pytest.fixture
def nurse(db):
    return staff_headers(db, "nurse", "Test Nurse")


def enrol(client, nurse, days_ago=5, **fields):
    sent = {"discharge_date": str(now().date() - timedelta(days=days_ago)), "consent_care_team": True, **fields}
    response = client.post("/staff/enrol", json=sent, headers=nurse)
    assert response.status_code == 200
    return response.json()


def link(client, code):
    return client.post("/mother/link", json={"link_code": code})


def outcome(client, headers, mother_id, value):
    return client.patch(f"/staff/mother/{mother_id}/baby-outcome", json={"baby_outcome": value}, headers=headers)


def rows(db, model):
    with Session(db) as session:
        return session.scalars(select(model)).all()


# --- link codes ---

def test_link_code_works_once_and_is_stored_hashed(client, db, nurse):
    out = enrol(client, nurse)
    code = out["link_code"]
    assert len(code) == 8 and set(code) <= set(sncu.LINK_LETTERS) and not set("01OIL") & set(sncu.LINK_LETTERS)
    [row] = rows(db, LinkCode)
    assert code not in (row.code_hash, row.mother_id) and len(row.code_hash) == 64
    assert timedelta(days=6) < row.expires_at - now() <= timedelta(days=7)

    response = link(client, f" {code.lower()} ")        # typed by hand
    assert response.status_code == 200 and response.json()["mother_id"] == out["mother_id"]
    headers = {"Authorization": f"Bearer {response.json()['token']}"}
    assert client.get(f"/mother/{out['mother_id']}/banner", headers=headers).status_code == 200
    again = link(client, code)
    assert (again.status_code, again.json()["detail"]) == (400, GENERIC)
    audit = [(a.who, a.what) for a in rows(db, AuditLog)]
    assert ("Test Nurse", f"enrol-link: issued a link code for mother {out['mother_id']}") in audit
    assert (f"mother {out['mother_id']}", "link-used") in audit
    assert not any(code in what for _, what in audit)


def test_expired_and_wrong_codes_give_the_same_error(client, db, nurse):
    code = enrol(client, nurse)["link_code"]
    with Session(db) as session:
        session.execute(update(LinkCode).values(expires_at=now() - timedelta(seconds=1)))
        session.commit()
    for bad in (code, "ZZZZZZZZ"):
        response = link(client, bad)
        assert (response.status_code, response.json()["detail"]) == (400, GENERIC)


def test_wrong_codes_are_rate_limited(client, db, nurse):
    code = enrol(client, nurse)["link_code"]
    for _ in range(backend.config.MAX_PIN_ATTEMPTS):
        assert link(client, "ZZZZZZZZ").status_code == 400
    assert link(client, "ZZZZZZZZ").status_code == 429
    assert link(client, code).status_code == 429            # even the right one has to wait
    for address, tries in sncu.wrong_tries.items():          # pretend the wait is over
        sncu.wrong_tries[address] = [t - timedelta(minutes=backend.config.LOCK_MINUTES + 1) for t in tries]
    assert link(client, code).status_code == 200


# --- cohort list ---

def test_cohort_has_no_free_text_and_sorts_by_alert_then_silence(client, db, nurse):
    quiet = enrol(client, nurse, days_ago=10, hospital="Test SNCU")["mother_id"]
    calm = enrol(client, nurse, days_ago=1)["mother_id"]
    urgent = enrol(client, nurse, days_ago=2, sncu_preterm=True)["mother_id"]
    client.post("/diary", json={"mother_id": urgent, "text": "I want to die"}, headers=her(urgent))
    client.post("/diary", json={"mother_id": calm, "text": "Slept well."}, headers=her(calm))
    out = client.get("/staff/sncu/mothers", headers=nurse).json()
    assert [m["mother_id"] for m in out] == [urgent, quiet, calm]
    assert set(out[0]) == {"mother_id", "days_postpartum", "low_start", "low_start_reasons", "hospital",
                           "baby_outcome", "last_diary_at", "days_silent", "open_alert_level",
                           "epds_due", "linked"}
    assert "want to die" not in str(out) and "Slept" not in str(out)
    assert (out[0]["open_alert_level"], out[0]["low_start_reasons"]) == ("EMERGENCY", ["preterm"])
    assert (out[1]["days_silent"], out[1]["last_diary_at"], out[1]["linked"]) == (10, None, False)
    assert out[1]["days_postpartum"] == 10 and out[1]["epds_due"]["due"] is True


def test_cohort_shows_who_has_linked(client, db, nurse):
    link(client, enrol(client, nurse)["link_code"])
    assert client.get("/staff/sncu/mothers", headers=nurse).json()[0]["linked"] is True


@pytest.mark.parametrize("role, cohort, summary, change", [
    ("nurse", 200, 200, 200), ("asha", 200, 200, 200), ("doctor", 200, 200, 200),
    ("on_call_phc", 200, 403, 403), (None, 401, 401, 401),
])
def test_roles(client, db, nurse, role, cohort, summary, change):
    mother_id = enrol(client, nurse)["mother_id"]
    headers = staff_headers(db, role, f"R {role}") if role else {}
    assert client.get("/staff/sncu/mothers", headers=headers).status_code == cohort
    assert client.get("/staff/sncu/summary", headers=headers).status_code == summary
    assert outcome(client, headers, mother_id, "home").status_code == change


# --- baby outcome ---

def test_changes_are_audited_and_bad_input_is_refused(client, db, nurse):
    mother_id = enrol(client, nurse)["mother_id"]
    assert outcome(client, nurse, mother_id, "home").status_code == 200
    assert outcome(client, nurse, mother_id, "readmitted").status_code == 200
    whats = [a.what for a in rows(db, AuditLog) if a.who == "Test Nurse" and "baby outcome" in a.what]
    assert whats == [f"baby outcome of mother {mother_id}: None -> home",
                     f"baby outcome of mother {mother_id}: home -> readmitted"]
    assert outcome(client, nurse, mother_id, "unknown").status_code == 422
    assert outcome(client, nurse, "nobody", "home").status_code == 404


def test_readmitted_sets_low_start_and_nothing_else(client, db, nurse):
    mother_id = enrol(client, nurse, days_ago=8)["mother_id"]
    assert client.get(f"/checkin/due/{mother_id}", headers=her(mother_id)).json()["reason"] != "day 7 check (low start)"
    out = outcome(client, nurse, mother_id, "readmitted").json()
    assert (out["low_start"], out["low_start_reasons"]) == (True, ["baby readmitted"])
    assert client.get(f"/checkin/due/{mother_id}", headers=her(mother_id)).json()["reason"] == "day 7 check (low start)"
    assert rows(db, Alert) == [] and rows(db, Mother)[0].bereavement is False


def questions(client, mother_id):
    return [q["topic"] for q in client.get(f"/checkin/adaptive/{mother_id}", headers=her(mother_id)).json()["questions"]]


def test_lost_raises_one_refer_and_skips_baby_questions(client, db, nurse):
    mother_id = enrol(client, nurse)["mother_id"]
    before = questions(client, mother_id)
    assert outcome(client, nurse, mother_id, "lost").status_code == 200
    assert outcome(client, nurse, mother_id, "lost").status_code == 200
    [alert] = rows(db, Alert)
    assert (alert.level, alert.kind, alert.status, alert.stale) == ("REFER", "bereavement", "open", False)
    assert rows(db, Mother)[0].bereavement is True
    [item] = client.get("/queue", headers=nurse).json()
    assert item["why_flagged"]["reason"] == REASON and "voice" not in item["why_flagged"]
    after = questions(client, mother_id)
    assert set(before) - set(after) == {"enjoyment", "sleep difficulty"} and SELF_HARM in after


def test_bereavement_alert_stays_open_even_after_a_change_back(client, db, nurse):
    mother_id = enrol(client, nurse)["mother_id"]
    outcome(client, nurse, mother_id, "lost")
    for value in ("home", "readmitted"):
        outcome(client, nurse, mother_id, value)
    with Session(db) as session:
        loop.refresh_stale_alerts(session, now=now() + timedelta(days=30))
        loop.check_missed_days(session)
    alert = rows(db, Alert)[0]
    assert (alert.kind, alert.status, alert.stale, alert.acknowledged_by) == ("bereavement", "open", False, None)
    assert rows(db, Mother)[0].bereavement is True
    outcome(client, nurse, mother_id, "lost")
    assert len([a for a in rows(db, Alert) if a.kind == "bereavement"]) == 1


def test_nothing_is_added_to_her_banner(client, db, nurse):
    out = enrol(client, nurse)
    headers = {"Authorization": f"Bearer {out['token']}"}
    path = f"/mother/{out['mother_id']}/banner"
    before = client.get(path, headers=headers).json()
    outcome(client, nurse, out["mother_id"], "lost")
    assert client.get(path, headers=headers).json() == before


# --- summary ---

def test_summary_of_an_empty_database(client, nurse):
    out = client.get("/staff/sncu/summary", headers=nurse).json()
    assert out.pop("generated_at").endswith("Z")
    assert out == {"enrolled": 0, "linked": 0, "low_start": 0, "epds_completed_14_days": 0,
                   "open_alerts": {"EMERGENCY": 0, "REFER": 0, "MONITOR": 0},
                   "alerts_closed_with_outcome": 0, "median_hours_to_acknowledge": None,
                   "mothers_silent_3_plus_days": 0}


def test_summary_counts_only(client, db, nurse):
    first = enrol(client, nurse, days_ago=10, sncu_preterm=True)
    link(client, first["link_code"])
    mother_id = first["mother_id"]
    client.post("/diary", json={"mother_id": "walk-in", "text": "I want to die"}, headers=her("walk-in"))     # not enrolled
    outcome(client, nurse, mother_id, "lost")
    enrol(client, nurse, days_ago=1)
    with Session(db) as session:
        session.execute(update(Alert).where(Alert.mother_id == mother_id).values(
            created_at=now() - timedelta(hours=5), acknowledged_at=now() - timedelta(hours=2),
            acknowledged_by="Dr. Rao", status="acknowledged"))
        for days in (1, 20):
            session.add(EpdsResult(mother_id=mother_id, answers=[0] * 10, lang="en", provisional=False,
                                   total=0, item10_points=0, flag=False, level="ROUTINE",
                                   created_at=now() - timedelta(days=days)))
        session.commit()
    out = client.get("/staff/sncu/summary", headers=nurse).json()
    out.pop("generated_at")
    assert out == {"enrolled": 2, "linked": 1, "low_start": 1, "epds_completed_14_days": 1,
                   "open_alerts": {"EMERGENCY": 0, "REFER": 1, "MONITOR": 0},
                   "alerts_closed_with_outcome": 0, "median_hours_to_acknowledge": 3.0,
                   "mothers_silent_3_plus_days": 1}


# --- seed and imports ---

def test_demo_cohort_is_seeded_once_with_nobody_lost(client, db, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    for _ in range(2):
        with Session(db) as session:
            backend.seed_demo.seed(session)
    with Session(db) as session:
        cohort = session.scalars(select(Mother).where(Mother.enrolled_by.is_not(None))).all()
        assert sorted(m.id for m in cohort) == sorted([
            "DEMO-DAY1", "DEMO-DAY7", "DEMO-DAY14", "DEMO-DAY40", "DEMO-LOWSTART", "DEMO-SILENT",
            "DEMO-READMIT", "DEMO-VOICE", "DEMO-ARC", "DEMO-REAL"])
        assert {m.hospital for m in cohort} == {"DEMO SNCU"}
        assert {m.baby_outcome for m in cohort} == {"home", "readmitted"}
        assert session.get(Mother, "DEMO-READMIT").low_start is True
        assert not any(m.bereavement for m in cohort)
        assert session.scalars(select(Alert).where(Alert.kind == "bereavement")).all() == []
    assert client.get("/checkin/due/DEMO-READMIT", headers=her("DEMO-READMIT")).json()["reason"] == "day 7 check (low start)"


def test_demo_voice_is_in_the_cohort_with_only_her_voice_alert(client, db, nurse, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    for _ in range(2):
        with Session(db) as session:
            backend.seed_demo.seed(session)
        with Session(db) as session:
            loop.check_missed_days(session)             # must not add a second alert for her
    [alert] = [a for a in rows(db, Alert) if a.mother_id == "DEMO-VOICE"]
    assert (alert.kind, alert.level, alert.status, alert.stale) == ("voice", "MONITOR", "open", False)
    with Session(db) as session:
        mother = session.get(Mother, "DEMO-VOICE")
        assert mother.consent_care_team and mother.enrolled_by == "Demo Nurse"
        assert (mother.low_start, mother.baby_outcome) == (False, "home")
    [row] = [m for m in client.get("/staff/sncu/mothers", headers=nurse).json()
             if m["mother_id"] == "DEMO-VOICE"]
    assert (row["days_postpartum"], row["open_alert_level"], row["days_silent"]) == (40, "MONITOR", 0)
    assert client.get("/staff/sncu/summary", headers=nurse).json()["enrolled"] == 10


def test_new_code_does_not_import_voice_internals():
    tree = ast.parse(Path(sncu.__file__).read_text(encoding="utf-8"))
    names = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    names += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    assert not [name for name in names if name.startswith("backend.voice")]
