"""Self sign-up and the clinic directory. All data is fake."""
from datetime import timedelta

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.community as community
from backend import sncu
from backend.checkin.mother_session import issue_token
from backend.db import Alert, AuditLog, COMMUNITY, Mother, create_tables, get_session, make_engine, now
from backend.loop import check_missed_days
from backend.main import app
from helpers import staff_headers, her

SELF_HARM = "I want to die"          # EMERGENCY by the keyword gate
REFER_TEXT = "I feel hopeless and worthless"          # REFER by the keyword gate
ALL_ANSWERS = [3, 3, 3, 3, 3, 3, 3, 3, 3, 0]


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    for table in (community.new_tries, community.clinic_hits, sncu.wrong_tries):
        table.clear()
    yield engine
    app.dependency_overrides.clear()
    for table in (community.new_tries, community.clinic_hits, sncu.wrong_tries):
        table.clear()
    engine.dispose()


@pytest.fixture
def client(db):
    return TestClient(app)


def sign_up(client, days=10, language="en"):
    reply = client.post("/mother/self-enrol", json={"days_postpartum": days, "language": language})
    assert reply.status_code == 200, reply.text
    body = reply.json()
    return body["mother_id"], {"Authorization": f"Bearer {body['token']}"}


def alerts(db):
    with Session(db) as session:
        return session.scalars(select(Alert)).all()


# --- A: self sign-up ---

def test_self_enrol_makes_a_community_mother_with_a_normal_token(client, db):
    mother_id, headers = sign_up(client, days=20)
    with Session(db) as session:
        mother = session.get(Mother, mother_id)
        assert mother.cohort == COMMUNITY
        assert mother.discharge_date == now().date() - timedelta(days=20)
        assert not mother.consent_care_team and mother.enrolled_by is None
        assert mother.hospital is None and mother.birth_weight_g is None and not mother.low_start
    # the token is a normal mother session: the check-in routes accept it
    assert client.get("/clinics", headers=headers).status_code == 200


def test_epds_schedule_is_the_same_as_for_other_mothers(client):
    mother_id, _ = sign_up(client, days=15)
    due = client.get(f"/checkin/due/{mother_id}", headers=her(mother_id)).json()
    assert due["due"] is True and due["reason"] == "day 14 check"


@pytest.mark.parametrize("body", [
    {"days_postpartum": -1, "language": "en"},
    {"days_postpartum": 366, "language": "en"},
    {"days_postpartum": "10", "language": "en"},
    {"days_postpartum": 10.5, "language": "en"},
    {"days_postpartum": True, "language": "en"},
    {"days_postpartum": 10, "language": "fr"},
    {"days_postpartum": 10},
    {"language": "en"},
    {"days_postpartum": 10, "language": "en", "name": "Asha"},          # no personal data accepted
    {"days_postpartum": 10, "language": "en", "phone": "9999999999"},
])
def test_self_enrol_rejects_bad_input(client, db, body):
    assert client.post("/mother/self-enrol", json=body).status_code == 422
    with Session(db) as session:
        assert session.scalars(select(Mother)).all() == []


def test_self_enrol_edges_are_accepted(client):
    sign_up(client, days=0)
    sign_up(client, days=365, language="kn")


def test_self_enrol_is_rate_limited_per_ip(client):
    for _ in range(5):
        sign_up(client)
    reply = client.post("/mother/self-enrol", json={"days_postpartum": 1, "language": "en"})
    assert reply.status_code == 429


def test_emergency_and_refer_still_return_the_tier_but_make_no_alert(client, db):
    mother_id, headers = sign_up(client)
    out = client.post("/diary", json={"mother_id": mother_id, "text": SELF_HARM}, headers=her(mother_id)).json()
    assert out["level"] == "EMERGENCY" and out["screen"] == "emergency" and out["helplines"]
    assert out["notified_staff"] is False
    assert out["suggested_care"] == {"kind": "clinic_list", "tier": "EMERGENCY"}

    refer = client.post("/diary", json={"mother_id": mother_id, "text": REFER_TEXT}, headers=her(mother_id)).json()
    assert refer["level"] == "REFER" and refer["screen"] == "refer" and refer["notified_staff"] is False
    assert refer["suggested_care"] == {"kind": "clinic_list", "tier": "REFER"}

    epds = client.post("/checkin/epds", headers=headers, json={"answers": ALL_ANSWERS, "lang": "en"}).json()
    assert epds["level"] in ("REFER", "EMERGENCY")
    assert epds["notified_staff"] is False
    assert epds["suggested_care"] == {"kind": "clinic_list", "tier": epds["level"]}
    assert alerts(db) == []             # nobody on staff gets anything


def test_routine_community_response_has_notified_false_and_no_suggested_care(client):
    mother_id, headers = sign_up(client)
    out = client.post("/diary", json={"mother_id": mother_id, "text": "A calm day, the baby slept."}, headers=her(mother_id)).json()
    assert out["level"] == "ROUTINE" and out["notified_staff"] is False and "suggested_care" not in out


def test_no_monitor_missed_days_or_voice_alerts_for_community(client, db):
    mother_id, _ = sign_up(client, days=10)
    with Session(db) as session:
        check_missed_days(session, now=now() + timedelta(days=5))
        community.is_community(session, mother_id)
    assert alerts(db) == []


def test_never_says_staff_were_notified(client, db):
    mother_id, headers = sign_up(client)
    out = client.post("/diary", json={"mother_id": mother_id, "text": SELF_HARM}, headers=her(mother_id)).json()
    assert "notified_staff" in out and out["notified_staff"] is not True
    assert "staff were" not in str(out).lower()


def test_sncu_mothers_are_completely_unchanged(client, db):
    with Session(db) as session:
        session.add(Mother(id="DEMO-SNCU1", enrolled_by="Demo Nurse", consent_care_team=True,
                           discharge_date=now().date() - timedelta(days=10)))
        session.commit()
        token = issue_token("DEMO-SNCU1", session)
    headers = {"Authorization": f"Bearer {token}"}
    out = client.post("/diary", json={"mother_id": "DEMO-SNCU1", "text": SELF_HARM}, headers=her("DEMO-SNCU1")).json()
    assert out["level"] == "EMERGENCY"
    assert "notified_staff" not in out and "suggested_care" not in out
    epds = client.post("/checkin/epds", headers=headers, json={"answers": ALL_ANSWERS, "lang": "en"}).json()
    assert "notified_staff" not in epds and "suggested_care" not in epds
    assert {a.mother_id for a in alerts(db)} == {"DEMO-SNCU1"} and len(alerts(db)) >= 2
    # a walk-in mother with no cohort (made by /diary) is also unchanged
    walk = client.post("/diary", json={"mother_id": "walk-in", "text": SELF_HARM}, headers=her("walk-in")).json()
    assert "notified_staff" not in walk
    assert any(a.mother_id == "walk-in" for a in alerts(db))


def test_community_mothers_are_not_in_staff_lists_and_only_counted_anonymously(client, db):
    sign_up(client)
    sign_up(client)
    staff = staff_headers(db, role="nurse", name="Nurse Test")
    assert client.get("/staff/sncu/mothers", headers=staff).json() == []
    assert client.get("/alerts", headers=staff).json() == []
    summary = client.get("/staff/sncu/summary", headers=staff).json()
    assert summary["enrolled"] == 0 and "community_self_enrolled" not in summary
    assert client.get("/staff/community/summary", headers=staff).json() == {"community_self_enrolled": 2}
    assert client.get("/staff/community/summary").status_code == 401


# --- B: clinics ---

def test_clinics_returns_the_list_with_verified_flag(client):
    _, headers = sign_up(client)
    rows = client.get("/clinics", headers=headers).json()
    assert len(rows) == 5
    for row in rows:
        assert set(row) == {"name", "area", "district", "phone", "hours", "kind", "verified"}
        assert row["name"].startswith("Sample ") and row["verified"] is False
        assert row["kind"] in ("PHC", "hospital", "counselling")


def test_clinics_filter_by_district(client):
    _, headers = sign_up(client)
    a = client.get("/clinics?district=Sample District A", headers=headers).json()
    b = client.get("/clinics?district=sample district b", headers=headers).json()
    assert len(a) == 3 and len(b) == 2 and all(r["district"] == "Sample District A" for r in a)
    assert client.get("/clinics?district=Nowhere", headers=headers).json() == []


def test_clinics_need_a_mother_token(client, db):
    assert client.get("/clinics").status_code == 401
    assert client.get("/clinics", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    assert client.get("/clinics", headers=staff_headers(db)).status_code == 401      # a staff token is not a mother's


def test_clinics_are_rate_limited(client):
    _, headers = sign_up(client)
    for _ in range(community.CLINIC_HITS_PER_MINUTE):
        assert client.get("/clinics", headers=headers).status_code == 200
    assert client.get("/clinics", headers=headers).status_code == 429


def test_a_bad_clinic_file_gives_a_plain_500_not_a_crash(client, tmp_path, monkeypatch):
    _, headers = sign_up(client)
    bad = tmp_path / "clinics.yaml"
    bad.write_text(yaml.safe_dump({"clinics": [{"name": "Sample X", "kind": "spa"}]}))
    monkeypatch.setattr(community, "CLINICS_FILE", bad)
    assert client.get("/clinics", headers=headers).status_code == 500


def test_the_shipped_directory_is_all_sample_and_unverified():
    rows = community.load_clinics()
    assert rows and all(r["name"].startswith("Sample ") and r["verified"] is False for r in rows)
