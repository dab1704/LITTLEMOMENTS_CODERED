"""Voice tests. All audio here is FAKE, made with numpy."""
import shutil
import subprocess
import tempfile
import wave
from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.main
from backend.db import Mother, VoiceClip, create_tables, get_session, make_engine, now
from backend.main import app
from backend.voice.baseline import compare
from backend.voice.pitch import analyze_clip
from backend.voice.try_real import DISCLAIMER, report
from backend.voice.trigger import add_voice_signal, voice_trigger

RATE = 16000


def make_wav(path, seconds=6, swing=0, noise=0.0):
    """A hum at 220 Hz. swing = how many semitones the pitch moves up and down."""
    t = np.arange(int(seconds * RATE)) / RATE
    pitch = 220 * 2 ** (swing * np.sin(2 * np.pi * 0.5 * t) / 12)
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    sound = sum(np.sin(k * phase) / k for k in (1, 2, 3)) * 0.3
    sound += noise * np.random.default_rng(0).standard_normal(len(t))
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
    return path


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


def add_clips(db, spreads, comparison="building_baseline", days_ago=0, ok=True):
    """Put clips straight into the database."""
    with Session(db) as session:
        if session.get(Mother, "m1") is None:
            session.add(Mother(id="m1"))
            session.flush()
        for spread in spreads:
            session.add(VoiceClip(
                mother_id="m1", duration_s=6, voiced_fraction=0.9,
                pitch_spread_semitones=spread, ok=ok, comparison=comparison,
                created_at=now() - timedelta(days=days_ago),
            ))
        session.commit()


def send(client, path, mother_id="m1"):
    with open(path, "rb") as f:
        return client.post("/voice", data={"mother_id": mother_id}, files={"audio": (path.name, f)})


# --- pitch.py ---

def test_varied_voice_has_bigger_spread_than_flat(tmp_path):
    varied = analyze_clip(make_wav(tmp_path / "varied.wav", swing=4))
    flat = analyze_clip(make_wav(tmp_path / "flat.wav", swing=0))
    assert varied["ok"] and flat["ok"]
    # a sine swing of 4 semitones has a standard deviation of about 2.8
    assert varied["pitch_spread_semitones"] == pytest.approx(2.8, abs=0.3)
    assert flat["pitch_spread_semitones"] < 0.2


@pytest.mark.parametrize("settings", [
    {"seconds": 2},               # too short
    {"noise": 0.6},               # too noisy
])
def test_poor_clip_is_ignored(tmp_path, settings):
    result = analyze_clip(make_wav(tmp_path / "bad.wav", **settings))
    assert result["ok"] is False
    assert result["reason"] == "signal too poor, ignored"


def test_mostly_silent_clip_is_ignored(tmp_path):
    path = make_wav(tmp_path / "hum.wav", seconds=1)
    with wave.open(str(path)) as f:
        hum = f.readframes(f.getnframes())
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(hum + bytes(2 * RATE * 9))   # 9 seconds of silence
    result = analyze_clip(path)
    assert result["voiced_fraction"] < 0.2
    assert result["ok"] is False


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_non_wav_is_converted_on_a_copy(tmp_path):
    wav = make_wav(tmp_path / "a.wav", swing=4)
    ogg = tmp_path / "a.ogg"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), str(ogg)], check=True)
    before = ogg.read_bytes()
    result = analyze_clip(ogg)
    assert result["ok"]
    assert result["pitch_spread_semitones"] == pytest.approx(2.8, abs=0.4)
    assert ogg.read_bytes() == before


# --- baseline.py ---

def test_fewer_than_3_good_clips_is_building_baseline(db):
    add_clips(db, [3.0, 3.0])
    add_clips(db, [3.0], ok=False)   # a poor clip does not count
    with Session(db) as session:
        assert compare("m1", 0.1, session) == "building_baseline"


def test_low_means_25_percent_below_her_own_baseline(db):
    add_clips(db, [4.0, 4.0, 4.0])
    with Session(db) as session:
        assert compare("m1", 3.0, session) == "low"
        assert compare("m1", 3.1, session) == "normal"


def test_baseline_uses_only_first_5_good_clips(db):
    add_clips(db, [4.0] * 5, days_ago=2)
    add_clips(db, [1.0] * 5)
    with Session(db) as session:
        assert compare("m1", 3.0, session) == "low"


# --- trigger.py ---

def test_3_low_clips_in_7_days_triggers_monitor(db):
    add_clips(db, [1.0, 1.0], comparison="low")
    with Session(db) as session:
        assert voice_trigger("m1", session) is False
    add_clips(db, [1.0], comparison="low", days_ago=6)
    with Session(db) as session:
        assert voice_trigger("m1", session) is True
        assert add_voice_signal("m1", "ROUTINE", session) == "MONITOR"
        # never lowers a higher level
        assert add_voice_signal("m1", "EMERGENCY", session) == "EMERGENCY"


def test_old_low_clips_do_not_trigger(db):
    add_clips(db, [1.0, 1.0], comparison="low")
    add_clips(db, [1.0], comparison="low", days_ago=8)
    with Session(db) as session:
        assert voice_trigger("m1", session) is False
        assert add_voice_signal("m1", "REFER", session) == "REFER"


# --- POST /voice ---

def test_flat_after_varied_baseline_is_low(client, tmp_path):
    varied = make_wav(tmp_path / "varied.wav", swing=4)
    flat = make_wav(tmp_path / "flat.wav", swing=0)
    for _ in range(3):
        assert send(client, varied).json()["comparison"] == "building_baseline"
    results = [send(client, flat).json() for _ in range(3)]
    assert [r["comparison"] for r in results] == ["low"] * 3
    assert [r["level"] for r in results] == ["ROUTINE", "ROUTINE", "MONITOR"]


def test_voice_stores_numbers_and_deletes_audio(client, db, tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(uploads))
    seen = []

    def spy(path):
        seen.append(Path(path))
        assert Path(path).exists()
        return analyze_clip(path)

    monkeypatch.setattr(backend.main, "analyze_clip", spy)

    response = send(client, make_wav(tmp_path / "a.wav", swing=4))
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert seen[0].parent.parent == uploads
    assert list(uploads.iterdir()) == []
    with Session(db) as session:
        [clip] = session.scalars(select(VoiceClip)).all()
        assert clip.pitch_spread_semitones == response.json()["pitch_spread_semitones"]


def test_poor_clip_is_not_compared(client, tmp_path):
    result = send(client, make_wav(tmp_path / "short.wav", seconds=2)).json()
    assert result["ok"] is False
    assert result["comparison"] is None


def test_unreadable_file_is_rejected_and_deleted(client, tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(uploads))
    junk = tmp_path / "junk.ogg"
    junk.write_bytes(b"not audio at all")
    assert send(client, junk).status_code == 400
    assert list(uploads.iterdir()) == []


def test_try_real_report(tmp_path):
    make_wav(tmp_path / "telugumom_happy.wav", swing=4)
    make_wav(tmp_path / "telugumomo_sad.wav", swing=2)    # same speaker, typo in name
    make_wav(tmp_path / "english_sad.wav", seconds=2)
    before = sorted((f.name, f.read_bytes()) for f in tmp_path.iterdir())
    text = report(tmp_path)
    [telugu] = [line for line in text.splitlines() if line.startswith("telugumom ")]
    assert "-50" in telugu                   # half the swing = about 50% lower
    assert "no comparison" in text           # english has no good positive clip
    assert text.endswith(DISCLAIMER)
    assert sorted((f.name, f.read_bytes()) for f in tmp_path.iterdir()) == before


def test_no_diagnosis_words_in_voice_code():
    root = Path(__file__).parent.parent / "backend"
    for file in [*(root / "voice").glob("*.py"), root / "main.py"]:
        # the one allowed use is the "this is not evidence" disclaimer
        code = file.read_text(encoding="utf-8").replace("not evidence of depression.", "")
        assert "depress" not in code.lower(), file.name
