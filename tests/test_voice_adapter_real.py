"""The adapter against Shreyas's REAL voice v2 code, on SYNTHETIC clips (no real audio).

The other adapter tests use fakes. This one checks the two things fakes cannot:
her baseline really grows from her first clips, and three flat clips really
raise one quiet MONITOR alert.
"""
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

pytest.importorskip("backend.voice.v2.analyse")      # skipped until Shreyas's PR is merged
pytest.importorskip("parselmouth")

from backend.db import Alert, Mother, VoiceMeasure, create_tables, make_engine, now  # noqa: E402
from backend.voice.v2 import synth                                                   # noqa: E402
from backend.voice_adapter import process_voice                                      # noqa: E402


def _flat(seed):
    """Quieter, slower, flatter, more pauses: still passes the gates."""
    return synth.make_waveform(duration_s=20.0, syllable_rate=2.5, phrase_s=3.0, pause_s=0.9,
                               f0_spread_st=1.0, gain=0.05, seed=seed)


def test_baseline_grows_then_three_flat_clips_raise_one_monitor(tmp_path):
    engine = make_engine("sqlite://")
    create_tables(engine)
    start = now()
    plan = [(25, "good"), (23, "good"), (21, "good"), (19, "good"), (17, "good"), (15, "good"),
            (13, "good"), (11, "good"), (3, "flat"), (2, "flat"), (1, "flat")]
    with Session(engine) as session:
        session.add(Mother(id="REAL-1", discharge_date=(start - timedelta(days=40)).date()))
        session.commit()
        results = []
        for i, (days_ago, kind) in enumerate(plan):
            wav = tmp_path / f"clip{i}.wav"
            synth.write_wav(wav, synth.preset_good(seed=i) if kind == "good" else _flat(i))
            results.append(process_voice(session, "REAL-1", wav, now=start - timedelta(days=days_ago)))
            session.commit()

        rows = session.scalars(select(VoiceMeasure).order_by(VoiceMeasure.id)).all()
        assert all(row.usable for row in rows), "the first clips must build her baseline"
        assert [r["checkin_early"] for r in results] == [False] * 10 + [True]
        alerts = session.scalars(select(Alert)).all()
        assert len(alerts) == 1 and alerts[0].level == "MONITOR"
        assert all("level" not in r and "p_voice_concern" not in r for r in results)
