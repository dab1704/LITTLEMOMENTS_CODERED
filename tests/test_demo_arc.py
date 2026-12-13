"""DEMO-ARC: 40 days of fake voice numbers, diary entries and EPDS check-ins. SYNTHETIC, no audio."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db import (Alert, AuditLog, DiaryEntry, EpdsResult, Mother, VoiceMeasure, create_tables, get_session,
                        make_engine)
from backend.main import app
from backend.seed_demo import ARC_MOTHER, seed_arc_mother
from helpers import staff_headers


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")      # a throwaway database, never the demo one
    create_tables(engine)

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with Session(engine) as session:
        seed_arc_mother(session)
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


def counts(db):
    with Session(db) as session:
        return [session.scalar(select(func.count()).select_from(model)) for model in
                (Mother, VoiceMeasure, DiaryEntry, EpdsResult, Alert, AuditLog)]


def trend(db, source):
    reply = TestClient(app).get(f"/staff/mothers/{ARC_MOTHER}/voice-trend?source={source}", headers=staff_headers(db))
    assert reply.status_code == 200
    return reply.json()


def test_demo_arc_exists_with_both_sources(db):
    with Session(db) as session:
        mother = session.get(Mother, ARC_MOTHER)
        assert mother.consent_care_team and mother.enrolled_by
        sources = set(session.scalars(select(VoiceMeasure.source).where(VoiceMeasure.mother_id == ARC_MOTHER)))
        assert sources == {"talk", "baby"}
        assert 28 <= session.scalar(select(func.count()).select_from(DiaryEntry)) <= 32
        assert session.scalar(select(func.count()).select_from(EpdsResult)) == 4


def test_the_trend_runs_to_day_40(db):
    talk = [clip["days_postpartum"] for clip in trend(db, "talk")["clips"]]
    assert min(talk) == 1 and max(talk) == 40                     # Talk: from day 1, one clip a day...
    assert 30 <= len(talk) <= 38 and len(set(range(1, 41)) - set(talk)) >= 3      # ...with a few days missing
    baby = [clip["days_postpartum"] for clip in trend(db, "baby")["clips"]]
    assert min(baby) == 2 and max(baby) == 40


FEATURES = ("pitch_spread_st", "pause_share", "speech_rate", "energy_db")


def test_the_talk_story_day_1_to_day_40(db):
    usable = [c for c in trend(db, "talk")["clips"] if c["usable"]]
    first, last = usable[0], usable[-1]
    assert first["days_postpartum"] == 1 and last["days_postpartum"] == 40
    steady = [c["features"]["pitch_spread_st"] for c in usable if c["days_postpartum"] <= 14]
    assert max(steady) < 1.12 * min(steady)                        # days 1 to 14 stay near her baseline
    f1, f40 = first["features"], last["features"]
    assert f40["pitch_spread_st"] < 0.7 * f1["pitch_spread_st"]    # pitch spread falls
    assert f40["speech_rate"] < 0.85 * f1["speech_rate"]           # speech slows
    assert f40["pause_share"] > 1.5 * f1["pause_share"]            # pauses grow
    assert f40["energy_db"] < f1["energy_db"] - 4                  # quieter
    assert all(f40[name] is not None for name in FEATURES)


def test_the_real_monitor_fires_on_its_own_for_talk(db):
    body = trend(db, "talk")
    assert body["voice_decision"]["fire"] is True                  # decided by the real rule, not stored
    counted = [c for c in body["clips"] if c["counted"]]
    assert len(counted) >= 3 and all(c["low"] and c["days_postpartum"] >= 34 for c in counted)
    assert not any(c["low"] for c in body["clips"] if c["days_postpartum"] <= 14)     # steady days are never low


def test_a_mother_cannot_open_the_staff_voice_view(db):
    from backend.checkin.mother_session import issue_token
    with Session(db) as session:
        token = issue_token(ARC_MOTHER, session)
    reply = TestClient(app).get(f"/staff/mothers/{ARC_MOTHER}/voice-trend", headers={"Authorization": f"Bearer {token}"})
    assert reply.status_code in (401, 403)


def test_no_emergency_alert_for_her(db):
    with Session(db) as session:
        levels = set(session.scalars(select(Alert.level).where(Alert.mother_id == ARC_MOTHER)))
        assert "EMERGENCY" not in levels
        assert all(level != "EMERGENCY" for level in session.scalars(select(EpdsResult.level)))
        assert all(entry.level == "ROUTINE" for entry in session.scalars(select(DiaryEntry)))      # real gate, gentle text
        assert all(result.item10_points == 0 for result in session.scalars(select(EpdsResult)))


def test_the_baby_stream_drifts_clearly(db):
    clips = [c for c in trend(db, "baby")["clips"] if c["usable"]]
    early = [c["features"]["pitch_spread_st"] for c in clips if c["days_postpartum"] < 20]
    late = [c["features"]["pitch_spread_st"] for c in clips if c["days_postpartum"] >= 36]
    assert sum(late) / len(late) < 0.7 * sum(early) / len(early)
    assert any(c["abstain_reason"] == "duration_under_15s" for c in trend(db, "baby")["clips"])


def test_seeding_twice_changes_nothing(db):
    before = counts(db)
    with Session(db) as session:
        seed_arc_mother(session)
    assert counts(db) == before


def test_the_numbers_are_the_same_every_time(db, tmp_path):
    other = make_engine(f"sqlite:///{tmp_path / 'other.db'}")
    create_tables(other)
    with Session(other) as session:
        seed_arc_mother(session)

    def numbers(engine):
        with Session(engine) as session:
            return [(r.source, r.features) for r in session.scalars(select(VoiceMeasure).order_by(VoiceMeasure.id))]

    assert numbers(db) == numbers(other)
    other.dispose()


def test_no_audio_or_path_fields_are_stored():
    assert not {"audio", "path", "uri", "transcript", "name"} & {c.name for c in VoiceMeasure.__table__.columns}


def test_demo_real_is_enrolled_with_no_clips_and_no_alerts(db, monkeypatch, tmp_path):
    from backend.seed_demo import REAL_MOTHER, seed_real_mother
    monkeypatch.setattr("backend.seed_demo.REAL_VOICE_FILE", tmp_path / "no-file.json")   # without the saved voice file
    with Session(db) as session:
        seed_real_mother(session)
        seed_real_mother(session)                      # twice: nothing changes
        mother = session.get(Mother, REAL_MOTHER)
        assert mother.consent_care_team and mother.enrolled_by == "Demo Nurse"
        assert session.scalar(select(func.count()).select_from(VoiceMeasure).where(VoiceMeasure.mother_id == REAL_MOTHER)) == 0
        assert session.scalar(select(func.count()).select_from(Alert).where(Alert.mother_id == REAL_MOTHER)) == 0
