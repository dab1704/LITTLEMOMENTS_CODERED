"""DEMO-REAL's saved voice numbers (backend/data/demo_real_voice.json): numbers only, seeded so Day 40 is today."""
import json
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import Alert, VoiceMeasure, create_tables, get_session, make_engine, now
from backend.main import app
from backend.seed_demo import REAL_MOTHER, REAL_VOICE_FILE, arc_moment, seed_real_mother
from backend.voice.v2.baseline import FEATURES, concern_p, concern_raw, signed_z
from backend.voice_view import voice_decision
from helpers import staff_headers
from tools.export_demo_voice import entries_from

ALLOWED = {"days_ago", "p_voice_concern", *FEATURES}


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with Session(engine) as session:
        seed_real_mother(session)
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


def rows(db):
    with Session(db) as session:
        return session.scalars(select(VoiceMeasure).where(VoiceMeasure.mother_id == REAL_MOTHER)
                               .order_by(VoiceMeasure.recorded_at)).all()


def test_the_file_holds_numbers_only():
    entries = json.loads(REAL_VOICE_FILE.read_text(encoding="utf-8"))
    assert [e["days_ago"] for e in entries] == list(range(39, -1, -1))
    for entry in entries:
        assert set(entry) == ALLOWED                      # no audio, path, transcript or name key
        assert all(value is None or isinstance(value, (int, float)) for value in entry.values())   # no text at all


def test_the_export_drops_everything_else_the_api_sends():
    clip = {"recorded_at": "2026-01-02T10:00:00Z", "features": {name: 1.0 for name in FEATURES},
            "p_voice_concern": 0.5, "source": "talk", "audio": "x.wav", "path": "C:/x"}
    older = {**clip, "recorded_at": "2026-01-01T10:00:00Z"}
    assert [(e["days_ago"], set(e)) for e in entries_from([older, clip])] == [(1, ALLOWED), (0, ALLOWED)]


def test_seeding_gives_40_clips_ending_today(db):
    clips = rows(db)
    assert len(clips) == 40 and all(c.usable and c.source == "talk" for c in clips)
    assert [(now().date() - c.recorded_at.date()).days for c in clips][1:] == list(range(38, -1, -1))
    assert all(c.recorded_at <= now() for c in clips)
    with Session(db) as session:
        seed_real_mother(session)                          # twice: nothing changes
    assert len(rows(db)) == 40


def test_recomputed_z_matches_the_stored_concern(db):
    """z is not in the file: it is worked out again, and must give the same p as the real analyser stored."""
    checked = [c for c in rows(db) if c.p_voice_concern is not None]
    assert len(checked) == 35
    for clip in checked:
        assert concern_p(concern_raw(signed_z(clip.z))) == pytest.approx(clip.p_voice_concern, abs=1e-6)


def test_staff_see_day_1_against_day_40(db):
    body = TestClient(app).get(f"/staff/mothers/{REAL_MOTHER}/voice-trend?source=talk",
                               headers=staff_headers(db)).json()
    first, last = body["clips"][0], body["clips"][-1]
    assert (first["days_postpartum"], last["days_postpartum"]) == (1, 40)
    assert last["features"]["pitch_spread_st"] < first["features"]["pitch_spread_st"]
    assert last["features"]["pause_share"] > first["features"]["pause_share"]
    assert body["baseline"] and body["top_movers"]
    assert body["voice_decision"]["fire"] and last["counted"]


def test_early_check_in_starts_on_day_27_and_makes_one_quiet_alert(db):
    today = now()
    with Session(db) as session:
        fired = [day for day in range(15, 41) if voice_decision(
            session, REAL_MOTHER, arc_moment(today, day) + timedelta(minutes=1), "talk")["fire"]]
        alerts = session.scalars(select(Alert).where(Alert.mother_id == REAL_MOTHER)).all()
    assert fired == list(range(27, 41))
    assert [(a.level, a.kind) for a in alerts] == [("MONITOR", "voice")]
