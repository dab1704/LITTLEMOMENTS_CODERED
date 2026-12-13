"""Every mother route needs her own login token. All data is fake.

POST /voice is covered in test_voice_auth.py.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.config
from backend import community, seed_demo, sncu
from backend.db import (AdaptiveAnswer, DiaryEntry, EpdsResult, Mother, create_tables, get_session, make_engine, now)
from backend.main import app
from helpers import mother_headers, staff_headers


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")      # a throwaway database
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    sncu.wrong_tries.clear()
    community.clinic_hits.clear()
    with Session(engine) as session:
        for mother_id in ("m1", "m2"):
            session.add(Mother(id=mother_id, discharge_date=now().date()))
        session.commit()
    yield engine
    app.dependency_overrides.clear()
    sncu.wrong_tries.clear()
    community.clinic_hits.clear()
    engine.dispose()


def rows(db, model):
    with Session(db) as session:
        return session.scalars(select(model)).all()


def call(route, headers=None):
    method, path, body = route
    return TestClient(app).request(method, path, json=body, headers=headers or {})


# routes that name a mother (in the path or the body): her token only, another mother's is 403
NAMES_HER = {
    "diary": ("POST", "/diary", {"mother_id": "m1", "text": "A calm day."}),
    "adaptive": ("GET", "/checkin/adaptive/m1", None),
    "answer": ("POST", "/checkin/adaptive/m1/answer", {"topic": "enjoyment", "answer": "fine"}),
    "due": ("GET", "/checkin/due/m1", None),
    "banner": ("GET", "/mother/m1/banner", None),
}
# routes with no mother id at all: the token alone says who she is
TOKEN_ONLY = {
    "entries": ("GET", "/diary/entries?start=2026-12-10T00:00:00Z&end=2026-12-11T00:00:00Z", None),
    "history": ("GET", "/diary/history", None),
    "epds": ("POST", "/checkin/epds", {"answers": [0] * 10, "lang": "en"}),
    "welcome": ("POST", "/mother/welcome-context", {"home_help": "family"}),
    "get name": ("GET", "/mother/first-name", None),
    "set name": ("PUT", "/mother/first-name", {"first_name": "Asha"}),
    "clinics": ("GET", "/clinics", None),
}
ALL = {**NAMES_HER, **TOKEN_ONLY}


@pytest.mark.parametrize("name", ALL)
@pytest.mark.parametrize("headers", [None, {"Authorization": "Bearer nope"}])
def test_no_token_or_a_bad_token_is_401(db, name, headers):
    assert call(ALL[name], headers).status_code == 401


@pytest.mark.parametrize("name", ALL)
def test_her_own_token_is_accepted(db, name):
    assert call(ALL[name], mother_headers(db, "m1")).status_code == 200


@pytest.mark.parametrize("name", NAMES_HER)
def test_another_mothers_token_is_403(db, name):
    assert call(NAMES_HER[name], mother_headers(db, "m2")).status_code == 403
    assert rows(db, DiaryEntry) == [] and rows(db, AdaptiveAnswer) == []


@pytest.mark.parametrize("name", [n for n in ALL if n != "banner"])      # staff may read the banner
def test_a_staff_token_is_not_a_mother_token(db, name):
    assert call(ALL[name], staff_headers(db)).status_code == 401


def test_another_mothers_token_never_reads_or_writes_hers(db):
    """Token-only routes have no id to refuse, so another token just gets that other mother's own data."""
    hers, other = mother_headers(db, "m1"), mother_headers(db, "m2")
    call(NAMES_HER["diary"], hers)
    call(TOKEN_ONLY["set name"], hers)
    assert call(TOKEN_ONLY["history"], other).json()["entries"] == []
    assert call(TOKEN_ONLY["get name"], other).json() == {"first_name": None}
    call(TOKEN_ONLY["epds"], other)
    assert [row.mother_id for row in rows(db, EpdsResult)] == ["m2"]


def test_an_emergency_diary_entry_still_reaches_the_safety_gate(db):
    reply = call(("POST", "/diary", {"mother_id": "m1", "text": "I want to die"}), mother_headers(db, "m1"))
    assert reply.json()["level"] == "EMERGENCY" and reply.json()["screen"] == "emergency"


# --- so that a new route cannot be added open by mistake ---

# these need no login on purpose: none of them takes a mother id
PUBLIC = {"/health", "/staff/login", "/mother/link", "/mother/self-enrol", "/demo/accounts", "/demo/login",
          "/checkin/epds/form", "/config/thresholds"}


def test_every_other_route_refuses_a_caller_with_no_token(db):
    client = TestClient(app)
    open_routes = []
    for path, methods in app.openapi()["paths"].items():
        if path in PUBLIC:
            continue
        url = path.replace("{mother_id}", "m1").replace("{alert_id}", "1")
        for method in methods:
            if client.request(method.upper(), url).status_code != 401:
                open_routes.append(f"{method.upper()} {path}")
    assert open_routes == []


def test_demo_mode_still_works_seed_then_demo_login_then_use_her_routes(db, monkeypatch):
    monkeypatch.setenv("MINDMOM_DEMO", "1")
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    with Session(db) as session:
        seed_demo.seed(session)      # seeding calls the diary and check-in functions directly, without a login
    token = TestClient(app).post("/demo/login", json={"id": "DEMO-DAY14"}).json()["token"]
    hers = {"Authorization": f"Bearer {token}"}
    for route in (("POST", "/diary", {"mother_id": "DEMO-DAY14", "text": "A calm day."}),
                  ("GET", "/checkin/adaptive/DEMO-DAY14", None),
                  ("GET", "/checkin/due/DEMO-DAY14", None),
                  ("GET", "/diary/history", None)):
        assert call(route, hers).status_code == 200, route
