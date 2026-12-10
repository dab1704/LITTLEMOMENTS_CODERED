"""Measure how much the pitch moves in one voice clip."""
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import parselmouth

PITCH_FLOOR = 75        # Hz
PITCH_CEILING = 600     # Hz
MIN_SECONDS = 5
MIN_VOICED = 0.2        # at least 20% of the clip must be voiced
MIN_HNR_DB = 5          # voice-to-noise ratio below this means "too noisy"
POOR = "signal too poor, ignored"


def convert_to_wav(path, folder):
    """Make a wav COPY with ffmpeg. The original file is not changed."""
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is not installed")
    copy = Path(folder) / "converted.wav"
    done = subprocess.run(
        ["ffmpeg", "-v", "error", "-protocol_whitelist", "file", "-i", str(path),
         "-vn", "-ac", "1", "-ar", "16000", str(copy)],
        capture_output=True, timeout=60,
    )
    if done.returncode != 0:
        raise ValueError("could not read this audio file")
    return copy


def load_sound(path):
    if Path(path).suffix.lower() == ".wav":
        try:
            return parselmouth.Sound(str(path))
        except parselmouth.PraatError:
            raise ValueError("could not read this audio file")
    # the temporary folder (and the copy in it) is deleted when we leave "with"
    with tempfile.TemporaryDirectory() as folder:
        return parselmouth.Sound(str(convert_to_wav(path, folder)))


def analyze_clip(path):
    """Return the numbers for one clip. ok=False means: do not use this clip."""
    sound = load_sound(path)
    result = {
        "duration_s": round(sound.duration, 2),
        "voiced_fraction": 0.0,
        "pitch_spread_semitones": None,
        "ok": False,
        "reason": POOR,
    }
    if sound.duration < MIN_SECONDS:
        return result

    pitch = sound.to_pitch(pitch_floor=PITCH_FLOOR, pitch_ceiling=PITCH_CEILING)
    frequencies = pitch.selected_array["frequency"]   # 0 where there is no voice
    voiced = frequencies > 0
    result["voiced_fraction"] = round(float(voiced.mean()), 3)
    if not voiced.any():
        return result

    # semitones compare pitch fairly between high and low voices
    semitones = 12 * np.log2(frequencies[voiced] / np.median(frequencies[voiced]))
    result["pitch_spread_semitones"] = round(float(semitones.std()), 3)

    # noise check: harmonics-to-noise ratio at the moments where there is voice
    harmonicity = sound.to_harmonicity_cc(minimum_pitch=PITCH_FLOOR)
    hnr = np.interp(pitch.xs()[voiced], harmonicity.xs(), harmonicity.values[0])
    if result["voiced_fraction"] >= MIN_VOICED and np.median(hnr) >= MIN_HNR_DB:
        result["ok"] = True
        result["reason"] = ""
    return result
