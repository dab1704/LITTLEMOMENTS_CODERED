"""EPDS form, language guard and mother-session tests."""
import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.checkin.form
import backend.main
from backend.checkin.form import log_available_languages
from backend.checkin.mother_session import issue_token
from backend.db import EpdsResult, MotherSession, create_tables, get_session, make_engine
from backend.main import app

PENDING = {"available": False, "reason": "validated wording pending"}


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


def login(db, mother_id="m1"):
    with Session(db) as session:
        return {"Authorization": f"Bearer {issue_token(mother_id, session)}"}


def get_form(client, lang):
    return client.get("/checkin/epds/form", params={"lang": lang})


def fake_form(folder, lang, extra=""):
    """A complete dummy form file."""
    lines = ["source: dummy source", "instructions: dummy", "stem: dummy", "items:"]
    for n in range(1, 11):
        lines += [f"  - number: {n}", "    text: dummy", "    direction: forward",
                  "    options: [a, b, c, d]"]
    (folder / f"epds_{lang}.yaml").write_text("\n".join(lines + [extra]), encoding="utf-8")


# --- the form ---

def test_english_form(client):
    form = get_form(client, "en").json()
    assert form["stem"] == "In the past 7 days:"
    assert form["instructions"].startswith("As you are pregnant")
    assert [item["number"] for item in form["items"]] == list(range(1, 11))
    # official order, top to bottom
    assert form["items"][0]["options"][0] == "As much as I always could"
    assert form["items"][9]["options"][-1] == "Never"
    for part in ("Cox", "Holden", "Sagovsky", "1987", "British Journal of Psychiatry"):
        assert part in form["source"]
    assert form["attribution_required"] is True


def test_form_never_reveals_scoring(client):
    form = get_form(client, "en").json()
    assert set(form) == {"language", "instructions", "stem", "items", "source", "attribution_required"}
    for item in form["items"]:
        assert set(item) == {"number", "text", "options"}
        assert all(isinstance(option, str) for option in item["options"])


def test_unknown_language(client):
    response = get_form(client, "../en")
    assert response.status_code == 404
    assert response.json() == {"available": False, "reason": "unknown language"}


@pytest.mark.parametrize("leftover", ['note: "TODO: paste validated item text"', "# TODO check this"])
def test_any_todo_blocks_the_language(client, tmp_path, monkeypatch, leftover):
    monkeypatch.setattr(backend.checkin.form, "FOLDER", tmp_path)
    fake_form(tmp_path, "kn", leftover)
    response = get_form(client, "kn")
    assert response.status_code == 404
    assert response.json() == PENDING
    assert "TODO" not in response.text


def test_finished_file_becomes_available(client, tmp_path, monkeypatch):
    monkeypatch.setattr(backend.checkin.form, "FOLDER", tmp_path)
    assert get_form(client, "kn").json() == PENDING      # no file yet
    fake_form(tmp_path, "kn")
    assert get_form(client, "kn").status_code == 200


def test_startup_logs_available_languages(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(backend.checkin.form, "FOLDER", tmp_path)
    fake_form(tmp_path, "en")
    fake_form(tmp_path, "kn", "# TODO")
    with caplog.at_level(logging.INFO):
        log_available_languages()
    assert "available: en" in caplog.text
    assert "pending: kn" in caplog.text


def test_startup_runs_the_check(monkeypatch):
    calls = []
    monkeypatch.setattr(backend.main, "create_tables", lambda: None)   # keep the real database untouched
    monkeypatch.setattr(backend.main, "log_available_languages", lambda: calls.append(True))
    with TestClient(app):
        assert calls == [True]


# --- submitting ---

@pytest.mark.parametrize("answers", [
    [0] * 9,                   # one item missing
    [],
    [0] * 11,
    [0] * 9 + [None],
    [0] * 9 + [4],
    [0] * 9 + [-1],
    [0] * 9 + [1.5],
    [0] * 9 + ["1"],
])
def test_missing_or_out_of_range_answers_are_rejected(client, db, answers):
    response = client.post("/checkin/epds", json={"answers": answers, "lang": "en"}, headers=login(db))
    assert response.status_code == 422
    with Session(db) as session:
        assert session.scalars(select(EpdsResult)).all() == []


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": "Basic abc"}])
def test_submit_needs_her_session(client, db, headers):
    response = client.post("/checkin/epds", json={"answers": [0] * 10, "lang": "en"}, headers=headers)
    assert response.status_code == 401


def test_mother_comes_from_the_session_only(client, db):
    headers = login(db, "her")
    named = client.post("/checkin/epds", json={"mother_id": "other", "answers": [0] * 10, "lang": "en"}, headers=headers)
    assert named.status_code == 422        # nobody can name another mother
    assert client.post("/checkin/epds", json={"answers": [0] * 10, "lang": "en"}, headers=headers).status_code == 200
    with Session(db) as session:
        assert session.scalars(select(EpdsResult.mother_id)).all() == ["her"]


def test_token_is_not_stored_in_the_database(client, db):
    token = login(db)["Authorization"].split()[1]
    with Session(db) as session:
        assert session.scalars(select(MotherSession)).one().token_hash != token
