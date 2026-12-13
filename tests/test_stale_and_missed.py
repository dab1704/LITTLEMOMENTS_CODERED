"""Stale notes and missed days. All data is fake. Nothing here may close an alert."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

import backend.config
import backend.main
import backend.seed_demo
from backend import loop
from backend.db import (Alert, AlertNote, AuditLog, DiaryEntry, EpdsResult, Mother, OnCallListItem,
                        VoiceMeasure, create_tables, get_session, make_engine, now)
from backend.enrol import enrol_mother
from backend.main import app
from backend.voice.v2.fixtures import load_demo_fixture
from helpers import staff_headers, her

STALE = "Voice change no longer present, please review and close"
AGAIN = "Voice change present again"
WRITTEN = "She has written again, please review and close"
REASON = "No diary entry for 3 days or more (quiet check, not a diagnosis)"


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
def session(db):
    with Session(db) as session:
        yield session


@pytest.fixture
def client(db):
    return TestClient(app)


def alerts(session, mother_id="m1"):
    session.expire_all()
    return session.scalars(select(Alert).where(Alert.mother_id == mother_id).order_by(Alert.id)).all()


def notes(session):
    return [n.note for n in session.scalars(select(AlertNote).order_by(AlertNote.id))]


def add_clip(session, when, p=0.9):
    session.add(VoiceMeasure(mother_id="m1", recorded_at=when, duration_s=20.0, usable=True,
                             features={"pitch_spread_st": 3.0}, p_voice_concern=p, engine="voice_v2"))


def voice_alert(session):
    """A day-40 mother with the scripted synthetic clips and her voice alert."""
    session.add(Mother(id="m1", discharge_date=now().date() - timedelta(days=40)))
    session.flush()
    for clip in load_demo_fixture()["clips"]:
        add_clip(session, clip["recorded_at"], clip["p_voice_concern"]) if clip["usable"] else None
    loop.raise_voice_alert(session, "m1")
    session.commit()


def add_epds(session, level, when):
    session.add(EpdsResult(mother_id="m1", answers=[0] * 10, lang="en", provisional=False, total=0,
                           item10_points=0, flag=False, level=level, created_at=when))
    session.commit()


def enrolled(session, days_ago=20, entry_days_ago=None, mother_id="m1"):
    enrol_mother(session, "Test Nurse", now().date() - timedelta(days=days_ago), False, True,
                 mother_id=mother_id)
    if entry_days_ago is not None:
        write_entry(session, now() - timedelta(days=entry_days_ago), mother_id)


def write_entry(session, when, mother_id="m1"):
    session.add(DiaryEntry(mother_id=mother_id, text="ok", level="ROUTINE", matched=[], created_at=when))
    session.commit()


# --- columns and kinds ---

def test_old_alerts_table_gets_the_new_columns(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as c:
        c.execute(text("CREATE TABLE alerts (id INTEGER PRIMARY KEY, mother_id VARCHAR NOT NULL, "
                       "entry_id INTEGER, epds_id INTEGER, level VARCHAR NOT NULL, status VARCHAR NOT NULL, "
                       "acknowledged_by VARCHAR, acknowledged_at DATETIME, created_at DATETIME NOT NULL, "
                       "escalated_at DATETIME, outcome VARCHAR, dismissed_by VARCHAR, dismiss_reason VARCHAR)"))
        c.execute(text("INSERT INTO alerts (mother_id, level, status, created_at) "
                       "VALUES ('m1', 'MONITOR', 'open', '2026-12-01 10:00:00')"))
    create_tables(engine)
    create_tables(engine)
    with Session(engine) as session:
        old = session.get(Alert, 1)
        assert (old.kind, old.stale, old.stale_at) == (None, False, None)
        assert loop.is_voice_alert(old)      # an old row with no kind is still voice
    engine.dispose()


def test_voice_alerts_have_a_kind_and_show_it(client, db, session):
    voice_alert(session)
    [alert] = client.get("/queue", headers=staff_headers(db)).json()
    assert (alert["kind"], alert["stale"]) == ("voice", False)


# --- stale voice alerts ---

def test_no_low_clip_for_7_days_makes_it_stale_once_and_never_closes_it(session):
    voice_alert(session)
    loop.refresh_stale_alerts(session)
    assert alerts(session)[0].stale is False
    later = now() + timedelta(days=8)
    loop.refresh_stale_alerts(session, now=later)
    loop.refresh_stale_alerts(session, now=later)
    [alert] = alerts(session)
    assert (alert.stale, alert.status, alert.acknowledged_by) == (True, "open", None)
    assert alert.stale_at == later and notes(session) == [STALE]
    assert len(session.scalars(select(AuditLog).where(AuditLog.what.like("%stale%"))).all()) == 1


def test_it_unstales_when_voice_fires_again(session):
    voice_alert(session)
    later = now() + timedelta(days=8)
    loop.refresh_stale_alerts(session, now=later)
    for hours in (1, 2, 3):
        add_clip(session, later - timedelta(hours=hours))
    session.commit()
    loop.refresh_stale_alerts(session, now=later)
    loop.refresh_stale_alerts(session, now=later)
    [alert] = alerts(session)
    assert (alert.stale, alert.stale_at) == (False, None) and notes(session) == [STALE, AGAIN]


def test_newer_routine_epds_makes_it_stale_and_it_stays_stale(session):
    voice_alert(session)
    add_epds(session, "ROUTINE", now() + timedelta(seconds=1))
    for _ in range(3):                      # the old low clips must not flip it back
        loop.refresh_stale_alerts(session, now=now() + timedelta(seconds=2))
    assert alerts(session)[0].stale is True and notes(session) == [STALE]


@pytest.mark.parametrize("level, days", [("ROUTINE", -50), ("MONITOR", 0)])
def test_older_or_non_routine_epds_does_not(session, level, days):
    voice_alert(session)
    add_epds(session, level, now() + timedelta(days=days, seconds=1))
    loop.refresh_stale_alerts(session, now=now() + timedelta(seconds=2))
    assert alerts(session)[0].stale is False


def test_closed_alerts_are_left_alone(session):
    voice_alert(session)
    session.execute(update(Alert).values(status="dismissed", acknowledged_by="Dr. Rao"))
    session.commit()
    loop.refresh_stale_alerts(session, now=now() + timedelta(days=8))
    assert alerts(session)[0].stale is False and notes(session) == []


# --- missed days ---

@pytest.mark.parametrize("days_ago, entry_days_ago", [(2, None), (20, 2), (0, None), (57, None)])
def test_no_missed_days_alert(session, days_ago, entry_days_ago):
    enrolled(session, days_ago, entry_days_ago)
    loop.check_missed_days(session)
    assert alerts(session) == []


def test_no_missed_days_alert_without_consent(session):
    session.add(Mother(id="m1", discharge_date=now().date() - timedelta(days=20)))
    session.commit()
    loop.check_missed_days(session)
    assert alerts(session) == []


@pytest.mark.parametrize("days_ago, entry_days_ago, silent", [(3, None, 3), (20, 4, 4), (56, None, 56)])
def test_one_quiet_missed_days_alert(client, db, session, days_ago, entry_days_ago, silent):
    enrolled(session, days_ago, entry_days_ago)
    loop.check_missed_days(session)
    loop.check_missed_days(session)
    [alert] = alerts(session)
    assert (alert.level, alert.kind, alert.entry_id, alert.epds_id) == ("MONITOR", "missed_days", None, None)
    assert notes(session) == [f"No diary entry for {silent} days"]
    assert not loop.is_voice_alert(alert)
    [shown] = client.get("/queue", headers=staff_headers(db)).json()
    assert shown["why_flagged"]["reason"] == REASON and "voice" not in shown["why_flagged"]


def test_no_second_alert_within_7_days_even_if_closed(session):
    enrolled(session)
    loop.check_missed_days(session)
    session.execute(update(Alert).values(status="dismissed", acknowledged_by="Dr. Rao"))
    session.commit()
    loop.check_missed_days(session, now=now() + timedelta(days=6))
    assert len(alerts(session)) == 1
    loop.check_missed_days(session, now=now() + timedelta(days=8))
    assert len(alerts(session)) == 2


def test_missed_days_goes_stale_when_she_writes_and_is_not_closed(session):
    enrolled(session)
    loop.check_missed_days(session)
    loop.refresh_stale_alerts(session)
    assert alerts(session)[0].stale is False
    write_entry(session, now() + timedelta(seconds=1))
    loop.refresh_stale_alerts(session)
    loop.refresh_stale_alerts(session)
    [alert] = alerts(session)
    assert (alert.stale, alert.status) == (True, "open") and notes(session)[1:] == [WRITTEN]


def test_missed_days_never_escalates(client, db, session):
    enrolled(session)
    loop.check_missed_days(session)
    session.execute(update(Alert).values(created_at=now() - timedelta(days=5)))
    session.commit()
    headers = staff_headers(db, "on_call_phc", "On Call")
    assert client.get("/alerts/escalated", headers=headers).json() == []
    assert client.get("/on_call_list", headers=headers).json() == []
    assert session.scalars(select(OnCallListItem)).all() == []


# --- a missed-days alert must not hide anything else ---

def test_it_does_not_swallow_a_monitor_diary_entry(client, session):
    enrolled(session)
    loop.check_missed_days(session)
    words = "I blame myself, I feel anxious, I could not sleep and I was crying."
    client.post("/diary", json={"mother_id": "m1", "text": words}, headers=her("m1"))
    client.get("/checkin/adaptive/m1", headers=her("m1"))
    kinds = [a.kind for a in alerts(session)]
    assert kinds[0] == "missed_days" and len(kinds) >= 2


def test_it_does_not_block_a_voice_alert(session):
    enrolled(session)
    loop.check_missed_days(session)
    loop.raise_voice_alert(session, "m1")
    session.commit()
    assert [a.kind for a in alerts(session)] == ["missed_days", "voice"]


# --- the timer ---

def test_timer_checks_are_throttled_and_errors_do_not_break_it(db, monkeypatch):
    calls = []

    def broken(session):
        calls.append("stale")
        raise RuntimeError("mother m1 said something private")

    monkeypatch.setattr(backend.main, "engine", db)
    monkeypatch.setattr(backend.main, "last_quiet_check", None)
    monkeypatch.setattr(loop, "refresh_stale_alerts", broken)
    monkeypatch.setattr(loop, "check_missed_days", lambda session: calls.append("missed"))
    monkeypatch.setattr(loop, "escalate_overdue", lambda session: calls.append("escalate"))
    messages = []
    monkeypatch.setattr(loop.log, "error", lambda message, *args: messages.append(message % args))
    backend.main.check_escalations()
    backend.main.check_escalations()
    assert calls == ["escalate", "stale", "missed", "escalate"]
    assert len(messages) == 1 and "private" not in messages[0]


# --- demo seed ---

def test_demo_silent_is_seeded_once(db, session, monkeypatch):
    monkeypatch.setattr(backend.config, "DEMO_MODE", True)
    for _ in range(2):
        with Session(db) as other:
            tokens = backend.seed_demo.seed(other)
    assert "DEMO-SILENT" in tokens
    [alert] = alerts(session, "DEMO-SILENT")
    assert (alert.kind, alert.level, alert.status) == ("missed_days", "MONITOR", "open")
    assert len(session.scalars(select(Alert).where(Alert.kind == "missed_days")).all()) == 1
    assert len(session.scalars(select(DiaryEntry).where(DiaryEntry.mother_id == "DEMO-SILENT")).all()) == 1
