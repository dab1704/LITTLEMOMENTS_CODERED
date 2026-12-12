"""The two optional welcome answers. Tap choices only; they never change any safety level."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.checkin.mother_session import issue_token
from backend.db import Mother, create_tables, get_session, make_engine
from backend.main import app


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


def new_mother(db):
    with Session(db) as session:
        session.add(Mother(id="m1"))
        session.commit()
        return {"Authorization": f"Bearer {issue_token('m1', session)}"}


def saved(db):
    with Session(db) as session:
        mother = session.get(Mother, "m1")
        return mother.home_help, mother.sleep_last_night


def test_new_columns_start_empty(db):
    new_mother(db)
    assert saved(db) == (None, None)


def test_answers_are_saved_for_her_own_token(db):
    headers = new_mother(db)
    reply = TestClient(app).post("/mother/welcome-context", headers=headers,
                                 json={"home_help": "family", "sleep_last_night": "little"})
    assert reply.status_code == 200 and saved(db) == ("family", "little")


def test_both_answers_are_optional(db):
    headers = new_mother(db)
    assert TestClient(app).post("/mother/welcome-context", headers=headers, json={}).status_code == 200
    assert saved(db) == (None, None)


@pytest.mark.parametrize("body", [{"home_help": "my mother-in-law is unkind"}, {"sleep_last_night": 5},
                                  {"note": "free text"}])
def test_only_the_tap_choices_are_accepted(db, body):
    headers = new_mother(db)
    assert TestClient(app).post("/mother/welcome-context", headers=headers, json=body).status_code == 422
    assert saved(db) == (None, None)


def test_no_token_is_refused(db):
    new_mother(db)
    assert TestClient(app).post("/mother/welcome-context", json={"home_help": "family"}).status_code == 401
