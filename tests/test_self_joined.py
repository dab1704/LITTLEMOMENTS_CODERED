"""Self-joined (community) mothers on the staff screens: a separate tab, labelled, no alerts, no words."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.checkin.mother_session import issue_token
from backend.db import Alert, TalkListen, VoiceMeasure, create_tables, get_session, make_engine, now
from backend.main import app
from helpers import staff_headers, make_wav, her
from backend import community, talk_asr, voice_adapter

SELF_HARM = "I want to die"


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    community.new_tries.clear()      # the sign-up limit is per address and remembered between tests
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def client():
    return TestClient(app)


def sign_up(client):
    body = client.post("/mother/self-enrol", json={"days_postpartum": 20, "language": "en"}).json()
    return body["mother_id"], {"Authorization": f"Bearer {body['token']}"}


def staff(db):
    return staff_headers(db, role="nurse", name="Nurse A")


def test_a_self_joined_mother_appears_under_self_joined_for_staff(client, db):
    mother_id, _ = sign_up(client)
    rows = client.get("/staff/community/mothers", headers=staff(db)).json()
    [row] = rows
    assert row["mother_id"] == mother_id and row["self_joined"] is True and row["level"] == "ROUTINE"
    assert row["latest_activity"] is None and row["talk_topics"]["total"] == 0 and "first_name" not in row
    # the main queue and the enrolled list are exactly as before
    assert client.get("/queue", headers=staff(db)).json() == []
    assert client.get("/staff/sncu/mothers", headers=staff(db)).json() == []


def test_first_name_shows_only_if_she_shared_it(client, db):
    mother_id, headers = sign_up(client)
    assert "first_name" not in client.get("/staff/community/mothers", headers=staff(db)).json()[0]
    client.put("/mother/first-name", headers=headers, json={"first_name": "Meera"})
    assert client.get("/staff/community/mothers", headers=staff(db)).json()[0]["first_name"] == "Meera"
    assert client.get(f"/staff/community/mothers/{mother_id}", headers=staff(db)).json()["first_name"] == "Meera"
    client.put("/mother/first-name", headers=headers, json={"first_name": None})
    assert "first_name" not in client.get("/staff/community/mothers", headers=staff(db)).json()[0]


def test_level_and_latest_activity_come_from_her_own_entries_and_no_alert_is_made(client, db):
    mother_id, headers = sign_up(client)
    reply = client.post("/diary", json={"mother_id": mother_id, "text": SELF_HARM}, headers=her(mother_id)).json()
    assert reply["screen"] == "emergency" and reply["notified_staff"] is False         # mother-facing wording unchanged
    [row] = client.get("/staff/community/mothers", headers=staff(db)).json()
    assert row["level"] == "EMERGENCY" and row["latest_activity"] == now().date().isoformat()
    with Session(db) as session:
        assert session.scalars(select(Alert)).all() == []                                # still no alert, no contact
    assert client.get("/queue", headers=staff(db)).json() == []                          # and not in the urgent list


def test_topics_appear_after_a_talk_clip(client, db):
    mother_id, _ = sign_up(client)
    with Session(db) as session:
        for topic in ("worried", "worried", "tired", "neutral"):
            session.add(TalkListen(mother_id=mother_id, source="talk", heard=True, intent=topic, gate_level="ROUTINE"))
        session.commit()
    [row] = client.get("/staff/community/mothers", headers=staff(db)).json()
    assert row["talk_topics"]["counts"] == {"worried": 2, "tired": 1} and row["talk_topics"]["total"] == 4
    assert row["latest_activity"] == now().date().isoformat()


def test_detail_opens_like_any_other_with_the_label_data(client, db):
    mother_id, headers = sign_up(client)
    client.post("/mother/welcome-context", headers=headers, json={"age_band": "25_29"})
    client.post("/checkin/epds", headers=headers, json={"lang": "en", "answers": [0, 1, 0, 1, 0, 1, 0, 1, 0, 0]})
    detail = client.get(f"/staff/community/mothers/{mother_id}", headers=staff(db)).json()
    assert detail["self_joined"] is True and detail["alerts"] == [] and len(detail["questionnaires"]) == 1
    assert set(detail["questionnaires"][0]) == {"created_at", "total", "item10_points", "level"}
    context = client.get(f"/staff/mothers/{mother_id}/context", headers=staff(db)).json()      # the shared-by-her card
    assert context["self_joined"] is True and context["talk_topics"]["days"] == 14
    assert [f["field"] for f in context["shared_by_her"]] == ["age_band"]
    assert client.get(f"/staff/mothers/{mother_id}/voice-trend", headers=staff(db)).status_code == 200


def test_staff_login_is_required_and_a_mother_cannot_read_it(client, db):
    mother_id, headers = sign_up(client)
    for path in ("/staff/community/mothers", f"/staff/community/mothers/{mother_id}"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=headers).status_code == 401
        assert client.get(path, headers={"Authorization": "Bearer nope"}).status_code == 401


def test_only_self_joined_mothers_are_in_the_detail_route(client, db):
    from backend.enrol import enrol_mother
    with Session(db) as session:
        enrol_mother(session, "Nurse", now().date(), False, True, mother_id="m1")
        session.commit()
    assert client.get("/staff/community/mothers/m1", headers=staff(db)).status_code == 404
    assert client.get("/staff/community/mothers/nobody", headers=staff(db)).status_code == 404
    assert client.get("/staff/community/mothers", headers=staff(db)).json() == []


def test_no_transcript_or_words_in_any_response(client, db, tmp_path, monkeypatch):
    mother_id, headers = sign_up(client)
    # her diary words and a spoken clip's words must never come back through the staff routes
    client.post("/diary", json={"mother_id": mother_id, "text": "my sunflower diary words"}, headers=her(mother_id))
    monkeypatch.setattr(voice_adapter, "_v2", lambda: (
        lambda wav, base, language=None: [{"usable": True, "abstain_reason": None, "duration_s": 20.0, "features": {"pitch": 1.0},
                                           "z": {"pitch": 0.0}, "p_voice_concern": 0.1, "engine": "fake"}],
        lambda clips, days, when: {"fire": False}))
    monkeypatch.setattr(talk_asr, "transcribe_detailed", lambda wav, language="en": {"status": "recognized", "reason": None,
                                                                                    "text": "my sunflower spoken words I am tired"})
    reply = client.post("/voice", data={"mother_id": mother_id, "listen": "true"},
                        files={"audio": ("a.wav", make_wav(tmp_path / "a.wav").read_bytes())},
                        headers=headers).json()
    assert reply["heard"] is True
    for path in ("/staff/community/mothers", f"/staff/community/mothers/{mother_id}", f"/staff/mothers/{mother_id}/context",
                 f"/staff/mothers/{mother_id}/voice-trend"):
        assert "sunflower" not in client.get(path, headers=staff(db)).text.lower(), path
    [row] = client.get("/staff/community/mothers", headers=staff(db)).json()
    assert row["talk_topics"]["counts"] == {"tired": 1}
