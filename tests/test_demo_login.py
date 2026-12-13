"""The demo-only login shortcut. All data is fake."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend import sncu
from backend.checkin.mother_session import fingerprint
from backend.db import Mother, MotherSession, create_tables, get_session, make_engine
from backend.main import app

DEMO_IDS = list(sncu.DEMO_ACCOUNTS)


@pytest.fixture
def db(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    sncu.wrong_tries.clear()
    with Session(engine) as session:     # the demo mothers, plus one real (non demo) mother
        for mother_id in [*DEMO_IDS, "M-REAL01"]:
            session.add(Mother(id=mother_id))
        session.commit()
    yield engine
    app.dependency_overrides.clear()
    sncu.wrong_tries.clear()
    engine.dispose()


@pytest.fixture
def demo(monkeypatch):
    monkeypatch.setenv("MINDMOM_DEMO", "1")


def test_both_routes_are_404_without_demo_mode(db, monkeypatch):
    monkeypatch.delenv("MINDMOM_DEMO", raising=False)
    client = TestClient(app)
    assert client.get("/demo/accounts").status_code == 404
    reply = client.post("/demo/login", json={"id": "DEMO-DAY1"})
    assert reply.status_code == 404
    assert reply.json() == client.get("/no/such/route").json()      # same body as a missing route


def test_accounts_list_has_ids_and_labels_only(db, demo):
    rows = TestClient(app).get("/demo/accounts").json()
    assert {r["id"] for r in rows} == set(DEMO_IDS)
    assert all(set(r) == {"id", "label"} for r in rows)
    assert {r["label"] for r in rows} == {"Day 1", "Day 7", "Day 14", "Day 40", "Low start", "Silent", "Voice",
                                          "Readmitted", "Day 40 story"}
    assert "token" not in str(rows).lower()


def test_accounts_list_leaks_no_token_even_after_login(db, demo):
    client = TestClient(app)
    token = client.post("/demo/login", json={"id": "DEMO-DAY1"}).json()["token"]
    assert token not in client.get("/demo/accounts").text


@pytest.mark.parametrize("mother_id", DEMO_IDS)
def test_login_works_for_each_demo_mother(db, demo, mother_id):
    reply = TestClient(app).post("/demo/login", json={"id": mother_id})
    assert reply.status_code == 200
    body = reply.json()
    assert set(body) == {"mother_id", "token"} and body["mother_id"] == mother_id
    with Session(db) as session:     # a normal stored mother session
        row = session.get(MotherSession, fingerprint(body["token"]))
        assert row is not None and row.mother_id == mother_id


def test_refuses_a_real_mother_and_unknown_ids(db, demo):
    client = TestClient(app)
    for bad in ["M-REAL01", "DEMO-M1", "DEMO-NOBODY", ""]:
        reply = client.post("/demo/login", json={"id": bad})
        assert reply.status_code == 404 and reply.json() == {"detail": "Not Found"}
    with Session(db) as session:
        assert session.scalars(select(MotherSession)).all() == []     # no token was made


def test_demo_id_not_seeded_is_refused(db, demo):
    with Session(db) as session:
        session.delete(session.get(Mother, "DEMO-DAY7"))
        session.commit()
    client = TestClient(app)
    assert client.post("/demo/login", json={"id": "DEMO-DAY7"}).status_code == 404
    assert "DEMO-DAY7" not in {r["id"] for r in client.get("/demo/accounts").json()}


def test_rate_limit_like_mother_link(db, demo):
    client = TestClient(app)
    for _ in range(5):
        assert client.post("/demo/login", json={"id": "M-REAL01"}).status_code == 404
    assert client.post("/demo/login", json={"id": "DEMO-DAY1"}).status_code == 429
