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


# --- "getting to know you" answers: band, first baby, where the baby is ---

def know(db):
    with Session(db) as session:
        m = session.get(Mother, "m1")
        return m.age_band, m.first_baby, m.baby_location


@pytest.mark.parametrize("body, expected", [
    ({"age_band": "under_18"}, ("under_18", None, None)),
    ({"age_band": "18_24", "first_baby": "yes", "baby_location": "home"}, ("18_24", "yes", "home")),
    ({"age_band": "25_29", "first_baby": "no", "baby_location": "hospital"}, ("25_29", "no", "hospital")),
    ({"age_band": "30_34", "baby_location": "sncu"}, ("30_34", None, "sncu")),
    ({"age_band": "35_plus"}, ("35_plus", None, None)),
])
def test_know_you_values_are_accepted(db, body, expected):
    headers = new_mother(db)
    assert TestClient(app).post("/mother/welcome-context", headers=headers, json=body).status_code == 200
    assert know(db) == expected


@pytest.mark.parametrize("body", [{"age_band": "27"}, {"age_band": 27}, {"first_baby": "maybe"},
                                  {"baby_location": "school"}, {"name": "Asha"}, {"age": 30}])
def test_know_you_bad_values_are_rejected(db, body):
    headers = new_mother(db)
    assert TestClient(app).post("/mother/welcome-context", headers=headers, json=body).status_code == 422
    assert know(db) == (None, None, None)


def test_know_you_fields_are_optional_and_do_not_wipe_each_other(db):
    headers = new_mother(db)
    client = TestClient(app)
    assert client.post("/mother/welcome-context", headers=headers, json={}).status_code == 200
    assert know(db) == (None, None, None)
    client.post("/mother/welcome-context", headers=headers, json={"first_baby": "yes"})
    client.post("/mother/welcome-context", headers=headers, json={"baby_location": "home"})
    assert know(db) == (None, "yes", "home")


def test_demo_and_existing_mothers_are_unaffected(db):
    """Old rows have the new columns empty, and nothing in the safety path reads them."""
    from backend.seed_demo import seed_arc_mother
    with Session(db) as session:
        seed_arc_mother(session)
        session.commit()
        demo = session.query(Mother).filter(Mother.id.like("DEMO-%")).all()
        assert demo and all((m.age_band, m.first_baby, m.baby_location) == (None, None, None) for m in demo)


def test_safety_code_never_reads_the_new_fields():
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent / "backend"
    for folder in ("safety", "voice/v2"):
        for path in (root / folder).rglob("*.py"):
            text = path.read_text(encoding="utf8")
            assert not any(w in text for w in ("age_band", "first_baby", "baby_location")), path
