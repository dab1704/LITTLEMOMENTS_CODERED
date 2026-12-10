"""Kannada DRAFT form: clearly labelled, same scoring order, real file still blocked."""
import shutil
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.checkin.form
from backend.checkin.mother_session import issue_token
from backend.db import EpdsResult, create_tables, get_session, make_engine
from backend.main import app
from helpers import staff_headers

CHECKIN = Path(__file__).parent.parent / "backend" / "checkin"
LABEL = "Team translation, not yet validated"


def load(name):
    return yaml.safe_load((CHECKIN / name).read_text(encoding="utf-8"))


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
    return TestClient(app, headers=staff_headers(db))


def submit(client, db, answers, lang):
    with Session(db) as session:
        token = issue_token("m1", session)
    return client.post("/checkin/epds", json={"answers": answers, "lang": lang},
                       headers={"Authorization": f"Bearer {token}"})


# no points at all: top option on items 1, 2, 4 and bottom option on the reverse items
NOTHING = [0, 0, 3, 0, 3, 3, 3, 3, 3, 3]


def test_kn_form_is_marked_as_a_draft(client):
    form = client.get("/checkin/epds/form?lang=kn").json()
    assert form["validated"] is False
    assert form["label"] == LABEL
    assert form["source"] == load("epds_en.yaml")["source"]
    assert [item["number"] for item in form["items"]] == list(range(1, 11))
    assert all(set(item) == {"number", "text", "options"} for item in form["items"])


def test_draft_has_the_same_order_and_directions_as_english():
    english, draft = load("epds_en.yaml"), load("epds_kn_draft.yaml")
    assert draft["validated"] is False
    assert "permission is pending" in draft["rights_note"]
    for ours, theirs in zip(draft["items"], english["items"], strict=True):
        assert (ours["number"], ours["direction"]) == (theirs["number"], theirs["direction"])
        assert len(ours["options"]) == 4
        assert len(set(ours["options"])) == 4


def test_draft_review_marks():
    lines = (CHECKIN / "epds_kn_draft.yaml").read_text(encoding="utf-8").splitlines()
    items = [line for line in lines if line.strip().startswith("- number:")]
    assert len(items) == 10 and all("# NEEDS NATIVE REVIEW" in line for line in items)
    assert "# NEEDS CLINICIAN REVIEW" in items[9]


def test_backtranslation_sheet_has_every_kannada_text():
    sheet = (CHECKIN / "epds_kn_backtranslation_sheet.md").read_text(encoding="utf-8")
    draft = load("epds_kn_draft.yaml")
    texts = [draft["instructions"], draft["stem"]]
    for item in draft["items"]:
        texts += [item["text"], *item["options"]]
    assert all(text in sheet for text in texts)
    # reviewers must not see the English while translating back
    assert "harming myself" not in sheet


def test_real_kannada_file_is_still_blocked(client, tmp_path, monkeypatch):
    shutil.copy(CHECKIN / "epds_kn.yaml", tmp_path)       # the real file, without the draft
    monkeypatch.setattr(backend.checkin.form, "FOLDER", tmp_path)
    response = client.get("/checkin/epds/form?lang=kn")
    assert response.status_code == 404
    assert response.json() == {"available": False, "reason": "validated wording pending"}


@pytest.mark.parametrize("option", [0, 1, 2])           # every answer except the last one
def test_item_10_in_kannada_is_still_emergency(client, db, option):
    result = submit(client, db, NOTHING[:9] + [option], "kn").json()
    assert result["level"] == "EMERGENCY"
    assert result["provisional"] is True
    assert [h["number"] for h in result["helplines"]] == ["14416", "112"]
    [alert] = client.get("/alerts").json()
    assert "item 10" in alert["why_flagged"] and "PROVISIONAL" in alert["why_flagged"]


def test_kannada_total_is_computed_and_marked_provisional(client, db):
    result = submit(client, db, [3, 3, 0, 3, 3, 3, 3, 3, 3, 3], "kn").json()
    assert (result["total"], result["level"], result["provisional"]) == (12, "MONITOR", True)
    [alert] = client.get("/alerts").json()
    assert "total 12" in alert["why_flagged"] and "PROVISIONAL" in alert["why_flagged"]
    with Session(db) as session:
        assert session.scalars(select(EpdsResult)).one().lang == "kn"


def test_english_is_not_provisional(client, db):
    result = submit(client, db, NOTHING[:9] + [0], "en").json()
    assert result["provisional"] is False
    [alert] = client.get("/alerts").json()
    assert "PROVISIONAL" not in alert["why_flagged"]


@pytest.mark.parametrize("body", [{"answers": NOTHING}, {"answers": NOTHING, "lang": "hi"}])
def test_language_must_be_stated(client, db, body):
    with Session(db) as session:
        token = issue_token("m1", session)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/checkin/epds", json=body, headers=headers).status_code == 422
