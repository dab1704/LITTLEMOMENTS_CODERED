"""Shruti on the Talk screen, with the transcriber replaced by a fake (no model needed).

Transcript text is only ever a local variable: these tests also check it is saved and sent nowhere.
"""
import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend import talk_asr, voice_adapter
from backend.db import Alert, AuditLog, Mother, TalkListen, VoiceMeasure, create_tables, get_session, make_engine, now
from backend.main import app
from helpers import mother_headers, make_wav
from datetime import timedelta

CHEERFUL = "I feel so happy and rested today, the baby is fine and we had a good day"
RISK = "I want to die"           # EMERGENCY in the safety gate (tests/test_safety.py)
MONITOR_PHRASE = "I cannot cope"  # MONITOR in the safety gate


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with Session(engine) as session:
        session.add(Mother(id="m1", discharge_date=now().date() - timedelta(days=30)))
        session.commit()
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def voice(monkeypatch):
    """Fake voice v2: one usable clip each time. `fire` is set by the test."""
    state = {"fire": False}

    def analyse_clip(wav_path, baseline, language=None):
        return [{"usable": True, "abstain_reason": None, "duration_s": 20.0, "features": {"pitch": 1.0},
                 "z": {"pitch": 0.0}, "p_voice_concern": 0.1, "engine": "fake"}]

    monkeypatch.setattr(voice_adapter, "_v2", lambda: (analyse_clip, lambda clips, days, when: {"fire": state["fire"]}))
    return state


def heard(monkeypatch, said, calls=None):
    def fake(wav_path, language="en"):
        if calls is not None:
            calls.append(language)
        return {"status": "recognized", "reason": None, "text": said}
    monkeypatch.setattr(talk_asr, "transcribe_detailed", fake)


def post(db, tmp_path, source="talk", listen=True):
    data = {"mother_id": "m1", "source": source}
    if listen:
        data["listen"] = "true"
    return TestClient(app).post("/voice", data=data, files={"audio": ("a.wav", make_wav(tmp_path / "a.wav").read_bytes())},
                                headers=mother_headers(db, "m1"))


def rows(db, model):
    with Session(db) as session:
        return session.scalars(select(model)).all()


def test_asr_disabled_changes_nothing(db, voice, tmp_path, monkeypatch):
    monkeypatch.delenv("ASR_ENABLED", raising=False)          # the real transcriber, switched off
    reply = post(db, tmp_path).json()
    assert reply == {"usable": True, "abstain_reason": None, "duration_s": 20.0, "checkin_early": False,
                     "heard": False, "reply_key": None}
    assert rows(db, TalkListen) == [] and len(rows(db, VoiceMeasure)) == 1 and rows(db, Alert) == []


def test_risk_words_raise_an_alert_and_send_the_help_path(db, voice, tmp_path, monkeypatch):
    heard(monkeypatch, RISK)
    reply = post(db, tmp_path).json()
    assert reply["heard"] is True and reply["reply_key"] == "reply_help"
    assert reply["screen"] == "emergency" and reply["helplines"] and reply["message"]     # same fields as POST /diary
    [alert] = rows(db, Alert)
    assert alert.level == "EMERGENCY" and alert.kind == "talk_words" and alert.entry_id is None
    assert len(rows(db, VoiceMeasure)) == 1                                                  # voice result kept


def test_refer_words_send_screen_refer(db, voice, tmp_path, monkeypatch):
    heard(monkeypatch, "I feel hopeless")
    reply = post(db, tmp_path).json()
    assert reply["screen"] == "refer" and reply["reply_key"] == "reply_help" and "helplines" not in reply
    assert [a.level for a in rows(db, Alert)] == ["REFER"]


def test_monitor_words_make_one_quiet_monitor_alert_then_a_note(db, voice, tmp_path, monkeypatch):
    heard(monkeypatch, MONITOR_PHRASE)
    first, second = post(db, tmp_path).json(), post(db, tmp_path).json()
    assert "screen" not in first and "screen" not in second
    assert [a.level for a in rows(db, Alert)] == ["MONITOR"]


def test_a_cheerful_transcript_never_lowers_or_closes_anything(db, voice, tmp_path, monkeypatch):
    voice["fire"] = True                                       # a voice alert is made by the voice step
    heard(monkeypatch, CHEERFUL)
    reply = post(db, tmp_path).json()
    [alert] = rows(db, Alert)
    assert alert.level == "MONITOR" and alert.kind == "voice" and alert.status == "open"
    assert reply["reply_key"] == "reply_neutral"               # combined concern: positive is not said over a MONITOR
    assert reply["checkin_early"] is True
    voice["fire"] = False                                      # and again later, with an open MONITOR already there
    again = post(db, tmp_path).json()
    assert again["reply_key"] == "reply_neutral"
    assert [(a.level, a.status) for a in rows(db, Alert)] == [("MONITOR", "open")]


def test_cheerful_with_no_concern_gets_the_positive_reply(db, voice, tmp_path, monkeypatch):
    heard(monkeypatch, CHEERFUL)
    assert post(db, tmp_path).json()["reply_key"] == "reply_positive"
    assert rows(db, Alert) == []


def test_only_metadata_is_stored_never_the_words(db, voice, tmp_path, monkeypatch):
    heard(monkeypatch, "I am so tired and my sunflower stitches hurt")
    post(db, tmp_path)
    [row] = rows(db, TalkListen)
    assert (row.mother_id, row.source, row.heard, row.gate_level) == ("m1", "talk", True, "ROUTINE")
    assert row.intent in ("tired", "physical") and row.created_at
    assert {c.name for c in TalkListen.__table__.columns} == {"id", "mother_id", "created_at", "source", "heard", "intent", "gate_level"}
    with Session(db) as session:                               # no table holds any of her words
        for table in session.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).scalars().all():
            for values in session.execute(text(f'SELECT * FROM "{table}"')).all():
                assert "sunflower" not in " ".join(map(str, values)).lower(), table


def test_the_response_has_heard_and_reply_key_but_no_text_or_intent(db, voice, tmp_path, monkeypatch):
    heard(monkeypatch, "I am so tired and my sunflower stitches hurt")
    reply = post(db, tmp_path).json()
    assert set(reply) == {"usable", "abstain_reason", "duration_s", "checkin_early", "heard", "reply_key"}
    assert reply["heard"] is True and reply["reply_key"].startswith("reply_")
    assert "sunflower" not in str(reply) and "intent" not in reply and "level" not in reply and "matched" not in reply


def test_transcript_is_not_logged(db, voice, tmp_path, monkeypatch, caplog):
    heard(monkeypatch, "my sunflower words " + RISK)
    with caplog.at_level(logging.DEBUG):
        post(db, tmp_path)
    assert "sunflower" not in caplog.text
    with Session(db) as session:
        assert not any("sunflower" in f"{a.who} {a.what}" for a in session.scalars(select(AuditLog)))


@pytest.mark.parametrize("source, listen", [("baby", True), ("baby", False), ("talk", False)])
def test_baby_copy_and_first_recording_are_never_transcribed(db, voice, tmp_path, monkeypatch, source, listen):
    calls = []
    heard(monkeypatch, RISK, calls)
    reply = post(db, tmp_path, source=source, listen=listen).json()
    assert calls == [] and reply["heard"] is False and reply["reply_key"] is None
    assert rows(db, TalkListen) == [] and rows(db, Alert) == []


@pytest.mark.parametrize("outcome", [
    {"status": "failed", "reason": "timeout", "text": None},
    {"status": "abstained", "reason": "no_text", "text": None},
    {"status": "failed", "reason": "model_unavailable", "text": None}])
def test_failure_or_silence_keeps_the_voice_result(db, voice, tmp_path, monkeypatch, outcome):
    voice["fire"] = True
    monkeypatch.setattr(talk_asr, "transcribe_detailed", lambda wav, language="en": outcome)
    reply = post(db, tmp_path).json()
    assert reply == {"usable": True, "abstain_reason": None, "duration_s": 20.0, "checkin_early": True,
                     "heard": False, "reply_key": None}
    assert [(a.level, a.kind) for a in rows(db, Alert)] == [("MONITOR", "voice")]
    assert [r.heard for r in rows(db, TalkListen)] == [False]


def test_an_exception_in_the_speech_step_keeps_the_voice_result(db, voice, tmp_path, monkeypatch, caplog):
    voice["fire"] = True

    def boom(wav, language="en"):
        raise RuntimeError("secret words in an error")
    monkeypatch.setattr(talk_asr, "transcribe_detailed", boom)
    with caplog.at_level(logging.DEBUG):
        reply = post(db, tmp_path).json()
    assert reply["usable"] is True and reply["checkin_early"] is True and reply["heard"] is False
    assert len(rows(db, VoiceMeasure)) == 1 and [a.kind for a in rows(db, Alert)] == ["voice"]
    assert "secret words" not in caplog.text


def test_the_text_gate_runs_before_the_topic(db, voice, tmp_path, monkeypatch):
    order = []
    real_gate, real_topic = talk_asr.check_text, talk_asr.topics.classify
    monkeypatch.setattr(talk_asr, "check_text", lambda t: (order.append("gate"), real_gate(t))[1])
    monkeypatch.setattr(talk_asr.topics, "classify", lambda t: (order.append("topic"), real_topic(t))[1])
    heard(monkeypatch, CHEERFUL)
    post(db, tmp_path)
    assert order == ["gate", "topic"]


def test_a_community_mother_gets_no_alert_but_still_the_help_path(db, voice, tmp_path, monkeypatch):
    with Session(db) as session:
        session.get(Mother, "m1").cohort = "community"
        session.commit()
    heard(monkeypatch, RISK)
    reply = post(db, tmp_path).json()
    assert reply["screen"] == "emergency" and reply["notified_staff"] is False and rows(db, Alert) == []
