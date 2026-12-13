"""EPDS scoring, schedule and mismatch tests. Uses a TEST-ONLY form with dummy text."""
from datetime import timedelta
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

import backend.checkin.epds
import backend.checkin.schedule
from backend.checkin.epds import MONITOR_AT, REFER_AT, level_for, score
from backend.checkin.mismatch import NOTE, mismatch
from backend.checkin.mother_session import issue_token
from backend.checkin.schedule import should_ask_epds
from backend.db import (Alert, AuditLog, DiaryEntry, EpdsResult, Mother, create_tables,
                        get_session, make_engine, now)
from backend.main import app
from helpers import staff_headers, her

CHECKIN = Path(__file__).parent.parent / "backend" / "checkin"
FORWARD = {1, 2, 4}


def answers(points):
    """Option indexes that earn these points, one value per item."""
    return [p if n in FORWARD else 3 - p for n, p in enumerate(points, start=1)]


LOW = answers([0] * 10)
HIGH = answers([3, 3, 3, 3, 1, 0, 0, 0, 0, 0])          # 13 points, item 10 = 0
TWELVE = answers([3, 3, 3, 3, 0, 0, 0, 0, 0, 0])
ITEM_10 = answers([0] * 9 + [1])


@pytest.fixture(autouse=True)
def test_form(monkeypatch):
    monkeypatch.setattr(backend.checkin.epds, "FORM_FILE", Path(__file__).parent / "fixtures" / "epds_test.yaml")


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


def add_mother(db, days_ago, low_start=False, diary_days_ago=0):
    """A mother discharged some days ago, with one calm diary entry."""
    with Session(db) as session:
        session.add(Mother(id="m1", discharge_date=(now() - timedelta(days=days_ago)).date(),
                           low_start=low_start))
        session.flush()
        if diary_days_ago is not None:
            session.add(DiaryEntry(mother_id="m1", text="She slept.", level="ROUTINE", matched=[],
                                   created_at=now() - timedelta(days=diary_days_ago)))
        session.commit()


def due(db):
    with Session(db) as session:
        return should_ask_epds("m1", session=session)


def submit(client, chosen, mother_id="m1"):
    session_source = app.dependency_overrides[get_session]()
    token = issue_token(mother_id, next(session_source))
    session_source.close()
    return client.post("/checkin/epds", json={"answers": chosen, "lang": "en"},
                       headers={"Authorization": f"Bearer {token}"})


def write(client, text):
    return client.post("/diary", json={"mother_id": "m1", "text": text}, headers=her("m1"))


def alert_levels(client):
    return [a["level"] for a in client.get("/alerts").json()]


# --- forms and scoring ---

@pytest.mark.parametrize("name", ["epds_en.yaml", "epds_kn.yaml"])
def test_real_forms_have_10_items_4_options_and_directions(name):
    items = yaml.safe_load((CHECKIN / name).read_text(encoding="utf-8"))["items"]
    assert [item["number"] for item in items] == list(range(1, 11))
    assert all(len(item["options"]) == 4 for item in items)
    assert [item["number"] for item in items if item["direction"] == "forward"] == [1, 2, 4]


def test_minimum_and_maximum():
    assert score(LOW) == {"total": 0, "item10_points": 0, "flag": False}
    assert score(answers([3] * 10)) == {"total": 30, "item10_points": 3, "flag": True}


def test_reverse_items_score_the_other_way():
    # choosing the FIRST option everywhere: 0 on forward items, 3 on reverse items
    assert score([0] * 10) == {"total": 21, "item10_points": 3, "flag": True}


def total_of(total):
    """Answers adding up to this total (up to 27), with item 10 = 0."""
    return answers([min(3, max(0, total - 3 * i)) for i in range(9)] + [0])


@pytest.mark.parametrize("total, level", [
    (0, "ROUTINE"), (9, "ROUTINE"), (10, "MONITOR"), (12, "MONITOR"), (13, "REFER"), (27, "REFER"),
])
def test_two_tiers(total, level):
    assert (MONITOR_AT, REFER_AT) == (10, 13)
    result = score(total_of(total))
    assert result["total"] == total
    assert result["flag"] is (total >= 13)
    assert level_for(result) == level


@pytest.mark.parametrize("points", [1, 2, 3])
@pytest.mark.parametrize("others", [0, 10, 13])
def test_item_10_beats_both_tiers(others, points):
    chosen = total_of(others)
    chosen[9] = 3 - points      # item 10 is reverse scored
    assert level_for(score(chosen)) == "EMERGENCY"


def test_english_form_matches_the_official_file():
    ours = yaml.safe_load((CHECKIN / "epds_en.yaml").read_text(encoding="utf-8"))
    official = yaml.safe_load((CHECKIN / "epds_en_official.yaml").read_text(encoding="utf-8"))
    for key in ("source", "instructions", "stem"):
        assert ours[key] == official[key]
    for mine, theirs in zip(ours["items"], official["items"], strict=True):
        assert mine["number"] == theirs["item"]
        for key in ("text", "options", "direction"):
            assert mine[key] == theirs[key]


def test_responses_show_the_source(client):
    assert submit(client, LOW).json()["source"] == "TEST-ONLY dummy source"
    assert client.get("/checkin/due/m1", headers=her("m1")).json()["source"] == "TEST-ONLY dummy source"


@pytest.mark.parametrize("bad", [[0] * 9, [0] * 11, [4] + [0] * 9, [-1] + [0] * 9, [True] * 10])
def test_bad_answers_are_refused(client, bad):
    with pytest.raises(ValueError):
        score(bad)
    assert submit(client, bad).status_code == 422


def test_item_10_is_emergency_whatever_the_total(client):
    assert score(ITEM_10)["total"] == 1
    assert level_for(score(ITEM_10)) == "EMERGENCY"
    result = submit(client, ITEM_10).json()
    assert result["level"] == "EMERGENCY"
    assert [h["number"] for h in result["helplines"]] == ["14416", "112"]
    assert alert_levels(client) == ["EMERGENCY"]


# --- endpoint ---

def test_flagged_result_is_saved_alerted_and_logged(client, db):
    result = submit(client, HIGH).json()
    assert (result["total"], result["level"]) == (13, "REFER")
    [alert] = client.get("/alerts").json()
    assert (alert["level"], alert["epds_id"], alert["entry_id"]) == ("REFER", result["epds_id"], None)
    with Session(db) as session:
        assert session.scalars(select(EpdsResult)).one().total == 13
        logged = " | ".join(row.what for row in session.scalars(select(AuditLog)))
    assert "saved EPDS result" in logged and "from EPDS" in logged


def test_middle_tier_creates_a_monitor_alert(client):
    result = submit(client, TWELVE).json()
    assert (result["level"], result["screen"]) == ("MONITOR", "normal")
    assert alert_levels(client) == ["MONITOR"]


def test_low_result_creates_no_alert(client):
    assert submit(client, LOW).json()["level"] == "ROUTINE"
    assert alert_levels(client) == []


def test_epds_alert_can_be_acknowledged(client):
    submit(client, HIGH)
    [alert] = client.get("/alerts").json()
    response = client.post(f"/alerts/{alert['id']}/acknowledge")
    assert response.status_code == 200


def test_alert_level_is_never_lowered(client):
    write(client, "I want to die")
    submit(client, LOW)
    submit(client, HIGH)
    assert alert_levels(client) == ["EMERGENCY", "REFER"]


def test_adaptive_check_in_sees_an_open_epds_alert(client):
    submit(client, HIGH)
    write(client, "I blame myself, I feel anxious, I could not sleep and I was crying.")
    assert client.get("/checkin/adaptive/m1", headers=her("m1")).json()["tracking_score"] == 4
    assert alert_levels(client) == ["REFER"]


# --- mismatch ---

def test_high_epds_with_calm_diary_is_noted(client):
    write(client, "I enjoyed the day and slept well.")
    assert submit(client, HIGH).json()["clinician_note"] == NOTE
    assert client.get("/alerts").json()[0]["note"] == NOTE


def test_low_epds_with_distressed_diary_is_noted(client, db):
    write(client, "I blame myself, I feel anxious, I could not sleep and I was crying.")
    assert submit(client, LOW).json()["clinician_note"] == NOTE
    with Session(db) as session:
        assert mismatch("m1", session=session) == NOTE


@pytest.mark.parametrize("diary, chosen", [
    (None, HIGH),                                   # no diary: nothing to differ from
    ("I enjoyed the day.", LOW),                    # both calm
    ("I feel anxious and I was crying.", HIGH),     # both show difficulty
])
def test_no_note_when_they_agree(client, diary, chosen):
    if diary:
        write(client, diary)
    assert submit(client, chosen).json()["clinician_note"] is None


def test_note_never_accuses():
    assert NOTE == "Answers and diary differ: check gently"


# --- schedule ---

@pytest.mark.parametrize("days, low_start, reason", [
    (14, False, "day 14"), (42, False, "day 42"), (7, True, "day 7"),
])
def test_scheduled_days_are_due(db, days, low_start, reason):
    add_mother(db, days, low_start)
    result = due(db)
    assert result["due"] is True and reason in result["reason"]


@pytest.mark.parametrize("days", [7, 13])
def test_other_days_are_not_due(db, days):
    add_mother(db, days)
    assert due(db)["due"] is False


def test_scheduled_day_is_done_once_answered(client, db):
    add_mother(db, 14)
    submit(client, LOW)
    assert due(db)["due"] is False


def test_voice_trigger_makes_it_due(db, monkeypatch):
    add_mother(db, 5)
    monkeypatch.setattr(backend.checkin.schedule, "voice_decision", lambda session, mother_id: {"fire": True})
    assert "voice" in due(db)["reason"]


def test_tracking_score_of_4_makes_it_due(client, db):
    add_mother(db, 5)
    write(client, "I blame myself, I feel anxious, I could not sleep and I was crying.")
    assert "tracking score" in due(db)["reason"]


@pytest.mark.parametrize("diary_days_ago", [3, None])
def test_3_days_of_silence_makes_it_due(db, diary_days_ago):
    add_mother(db, 5, diary_days_ago=diary_days_ago)
    result = due(db)
    assert result["due"] is True and "3 days" in result["reason"]


def test_recent_epds_is_not_repeated_by_a_trigger(client, db):
    add_mother(db, 30, diary_days_ago=5)
    submit(client, LOW)
    assert due(db)["due"] is False
    with Session(db) as session:      # a week later the silence counts again
        session.execute(update(EpdsResult).values(created_at=now() - timedelta(days=8)))
        session.commit()
    assert "3 days" in due(db)["reason"]


def test_due_endpoint(client, db):
    add_mother(db, 14)
    assert client.get("/checkin/due/m1", headers=her("m1")).json()["due"] is True
    assert client.get("/checkin/due/nobody", headers=her("m1")).status_code == 403
    with Session(db) as session:
        assert should_ask_epds("nobody", session=session)["reason"] == "unknown mother"
