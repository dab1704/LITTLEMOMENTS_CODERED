"""A mother may choose to show her FIRST name on her record. Her own token only; letters, spaces, hyphens."""
import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.checkin.mother_session import issue_token
from backend.db import Alert, AuditLog, Mother, VoiceMeasure, create_tables, get_session, make_engine, now
from backend.enrol import enrol_mother
from backend.main import DiaryIn, add_diary_entry, app
from backend.seed_demo import DEMO_FIRST_NAMES, seed_first_names
from helpers import staff_headers

PATH = "/mother/first-name"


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


def make(db, mother_id):
    """An enrolled mother who agreed to the care team, and her own token."""
    with Session(db) as session:
        enrol_mother(session, "Nurse", now().date(), False, True, mother_id=mother_id)
        session.commit()
        return {"Authorization": f"Bearer {issue_token(mother_id, session)}"}


def stored(db, mother_id="m1"):
    with Session(db) as session:
        return session.get(Mother, mother_id).first_name


def test_starts_empty_and_is_off_by_default(db):
    headers = make(db, "m1")
    assert stored(db) is None
    assert TestClient(app).get(PATH, headers=headers).json() == {"first_name": None}


def test_set_then_read_back_after_logging_in_again(db):
    headers = make(db, "m1")
    client = TestClient(app)
    assert client.put(PATH, headers=headers, json={"first_name": "  Anna-Maria "}).json() == {"first_name": "Anna-Maria"}
    with Session(db) as session:                                  # a new login = a new token
        again = {"Authorization": f"Bearer {issue_token('m1', session)}"}
    assert client.get(PATH, headers=again).json() == {"first_name": "Anna-Maria"}


def test_clear_deletes_the_stored_value(db):
    headers = make(db, "m1")
    client = TestClient(app)
    client.put(PATH, headers=headers, json={"first_name": "Meera"})
    for cleared in ({"first_name": None}, {"first_name": ""}, {"first_name": "   "}):
        client.put(PATH, headers=headers, json={"first_name": "Meera"})
        assert client.put(PATH, headers=headers, json=cleared).json() == {"first_name": None}
        assert stored(db) is None


def test_another_mothers_token_changes_nothing_of_hers(db):
    make(db, "m1")
    other = make(db, "m2")
    TestClient(app).put(PATH, headers=other, json={"first_name": "Zara"})
    assert stored(db, "m1") is None and stored(db, "m2") == "Zara"      # her own record only, no id is accepted
    assert TestClient(app).put(PATH, headers=other, json={"first_name": "Zara", "mother_id": "m1"}).status_code == 422
    assert TestClient(app).put(PATH, json={"first_name": "Zara"}).status_code == 401      # no token, nothing
    assert TestClient(app).get(PATH, headers=other).json() == {"first_name": "Zara"}


@pytest.mark.parametrize("bad", ["Meera2", "meera@mail.com", "98765 43210", "9876543210", "Meera_D", "Mee.ra",
                                 "A" * 31, "---", "Meera <b>", "Meera\nDevi"])
def test_digits_emails_phone_numbers_and_long_names_are_refused(db, bad):
    headers = make(db, "m1")
    assert TestClient(app).put(PATH, headers=headers, json={"first_name": bad}).status_code == 422
    assert stored(db) is None


def test_letters_spaces_hyphens_and_30_characters_are_fine(db):
    headers = make(db, "m1")
    client = TestClient(app)
    assert client.put(PATH, headers=headers, json={"first_name": "A" * 30}).status_code == 200
    assert client.put(PATH, headers=headers, json={"first_name": "Mary Ann-Lee"}).status_code == 200
    assert client.put(PATH, headers=headers, json={"first_name": "ಕಾವ್ಯ"}).status_code == 200      # any script's letters


def test_the_audit_log_never_holds_the_name(db):
    headers = make(db, "m1")
    client = TestClient(app)
    client.put(PATH, headers=headers, json={"first_name": "Meera"})
    client.put(PATH, headers=headers, json={"first_name": None})
    with Session(db) as session:
        lines = [(row.who, row.what) for row in session.scalars(select(AuditLog)) if "first name" in row.what]
        assert lines == [("m1", "first name set"), ("m1", "first name cleared")]
        assert not any("meera" in f"{row.who} {row.what}".lower() for row in session.scalars(select(AuditLog)))


def test_the_name_is_not_logged_in_the_server_log(db, caplog):
    headers = make(db, "m1")
    with caplog.at_level(logging.DEBUG):
        TestClient(app).put(PATH, headers=headers, json={"first_name": "Meera"})
    assert "Meera" not in caplog.text


def test_the_name_is_in_no_voice_table_and_no_alert_text(db):
    headers = make(db, "m1")
    TestClient(app).put(PATH, headers=headers, json={"first_name": "Meera"})
    with Session(db) as session:
        add_diary_entry(DiaryIn(mother_id="m1", text="I want to die"), session)
        session.commit()
        assert "first_name" not in {c.name for c in VoiceMeasure.__table__.columns}
        assert not {"name"} & {c.name for c in VoiceMeasure.__table__.columns}
        # look through every text value in every table except the one place she chose to keep it
        for table in session.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).scalars().all():
            if table == "mothers":
                continue
            for row in session.execute(text(f'SELECT * FROM "{table}"')).all():
                assert "meera" not in " ".join(str(value) for value in row).lower(), table
        assert session.scalars(select(Alert)).all()                # an alert exists, and still has no name in it


def test_staff_see_the_name_only_when_she_chose_it(db):
    headers = make(db, "m1")
    make(db, "m2")
    staff = staff_headers(db, role="nurse", name="Nurse A")
    client = TestClient(app)
    with Session(db) as session:                                    # a diary entry so each has a queue row
        add_diary_entry(DiaryIn(mother_id="m1", text="I want to die"), session)
        add_diary_entry(DiaryIn(mother_id="m2", text="I want to die"), session)
        session.commit()
    rows = {row["mother_id"]: row for row in client.get("/queue", headers=staff).json()}
    assert "first_name" not in rows["m1"] and "first_name" not in rows["m2"]       # off by default: code only
    client.put(PATH, headers=headers, json={"first_name": "Meera"})
    rows = {row["mother_id"]: row for row in client.get("/queue", headers=staff).json()}
    assert rows["m1"]["first_name"] == "Meera" and "first_name" not in rows["m2"]
    cohort = {row["mother_id"]: row for row in client.get("/staff/sncu/mothers", headers=staff).json()}
    assert cohort["m1"]["first_name"] == "Meera" and "first_name" not in cohort["m2"]
    detail = client.get("/staff/mothers/m1/context", headers=staff).json()
    assert detail["first_name"] == "Meera" and detail["mother_id"] == "m1"
    client.put(PATH, headers=headers, json={"first_name": None})
    assert "first_name" not in client.get("/staff/mothers/m1/context", headers=staff).json()


def test_sign_up_and_link_code_still_take_no_name(db):
    client = TestClient(app)
    assert client.post("/mother/self-enrol", json={"days_postpartum": 10, "language": "en", "name": "Asha"}).status_code == 422
    assert client.post("/mother/self-enrol", json={"days_postpartum": 10, "language": "en", "first_name": "Asha"}).status_code == 422
    assert client.post("/mother/welcome-context", headers=make(db, "m1"), json={"first_name": "Asha"}).status_code == 422


def test_demo_mothers_get_invented_names_and_a_chosen_one_is_kept(db):
    make(db, "DEMO-ARC")
    make(db, "DEMO-REAL")
    with Session(db) as session:
        session.get(Mother, "DEMO-REAL").first_name = "Chosen"
        session.commit()
        seed_first_names(session)
        assert session.get(Mother, "DEMO-ARC").first_name == DEMO_FIRST_NAMES["DEMO-ARC"]
        assert session.get(Mother, "DEMO-REAL").first_name == "Chosen"
    assert len(set(DEMO_FIRST_NAMES.values())) == len(DEMO_FIRST_NAMES)
