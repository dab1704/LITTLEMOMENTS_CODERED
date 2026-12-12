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


def test_the_trend_runs_from_about_day_2_to_day_40(db):
    for source in ("talk", "baby"):
        days = [clip["days_postpartum"] for clip in trend(db, source)["clips"]]
        assert min(days) == 2 and max(days) >= 38
    assert trend(db, "baby")["clips"][-1]["days_postpartum"] == 40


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
