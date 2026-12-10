"""Audio loading, the three abstain gates, and the four features (decisions D9, D10).

Rules this file follows:
  * parselmouth + numpy only. No database, no network.
  * It must NOT import backend.db, backend.main, backend.loop, backend.auth
    or backend.safety (checked by a test).
  * A gate failure means ABSTAIN with a reason, never a low score.

The four features (D9):
  pitch_spread_st  p95 minus p5 of f0, in semitones (12 * log2(p95/p5))
  pause_share      fraction of the clip that is not speech, 0.0 - 1.0
  speech_rate      syllable nuclei per second OF SPEECH
  energy_db        overall RMS level in dBFS
"""

from __future__ import annotations

import parselmouth
import numpy as np

# --- gate thresholds (D10) -------------------------------------------------
MIN_DURATION_S = 15.0          # recorder UI targets 20 s (decision D14)
MIN_LEVEL_RANGE_DB = 10.0      # a level-range PROXY, this is NOT a true SNR
MIN_SPEECH_SECONDS = 5.0
MIN_SPEECH_FRACTION = 0.20

# --- measurement settings --------------------------------------------------
FRAME_S = 0.050                # 50 ms frames for level and voice activity
ENVELOPE_FRAME_S = 0.025       # 25 ms window, 10 ms hop, for the syllable envelope
ENVELOPE_HOP_S = 0.010
SMOOTH_FRAMES = 5              # 50 ms smoothing of the envelope
VAD_MARGIN_DB = 12.0           # speech = noise floor (p10) + this many dB
NOISE_FLOOR_PCT = 10.0
LEVEL_LOW_PCT = 5.0
LEVEL_HIGH_PCT = 95.0

PITCH_TIME_STEP_S = 0.01
PITCH_FLOOR_HZ = 75.0
PITCH_CEILING_HZ = 600.0
MIN_VOICED_FRAMES = 10

PEAK_MIN_GAP_S = 0.12          # syllable nuclei are at least 120 ms apart
PEAK_MARGIN_DB = 1.5           # a nucleus must sit this far above the speech level

ENGINE = "voice_v2"


class FeatureError(Exception):
    """A feature could not be measured. Carries the abstain reason."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def load_sound(audio_path):
    """Read the WAV Debangshu converted (16 kHz mono) into a parselmouth Sound.

    Stereo is reduced to channel 1. Anything unreadable raises, the caller abstains.
    """
    return parselmouth.Sound(str(audio_path))


def as_mono(sound):
    """Channel 1 if the file happens to be stereo."""
    if sound.n_channels > 1:
        return sound.extract_channel(1)
    return sound


def _frame_db(samples, sample_rate, frame_s):
    """Level of every frame in dBFS. Short or empty input returns a silent level."""
    n = max(1, int(round(sample_rate * frame_s)))
    if samples.size == 0:
        return np.array([-240.0])
    n_frames = max(1, int(np.ceil(samples.size / n)))
    padded = np.zeros(n_frames * n, dtype=float)
    padded[: samples.size] = samples
    frames = padded.reshape(n_frames, n)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    return 20.0 * np.log10(rms + 1e-12)


def measure_gates(sound):
    """Run the three abstain gates (D10) on a loaded sound.

    Returns a dict:
      duration_s, level_range_db, speech_seconds, speech_fraction, ok, reason
    reason is None when every gate passes.
    """
    sound = as_mono(sound)
    duration_s = float(sound.duration)
    samples = np.asarray(sound.values, dtype=float).reshape(-1)
    sample_rate = float(sound.sampling_frequency)

    if duration_s < MIN_DURATION_S:
        return {
            "duration_s": duration_s,
            "level_range_db": 0.0,
            "speech_seconds": 0.0,
            "speech_fraction": 0.0,
            "ok": False,
            "reason": "duration_under_15s",
        }

    db = _frame_db(samples, sample_rate, FRAME_S)
    level_range_db = float(
        np.percentile(db, LEVEL_HIGH_PCT) - np.percentile(db, LEVEL_LOW_PCT)
    )
    if level_range_db < MIN_LEVEL_RANGE_DB:
        return {
            "duration_s": duration_s,
            "level_range_db": level_range_db,
            "speech_seconds": 0.0,
            "speech_fraction": 0.0,
            "ok": False,
            "reason": "level_range_under_10db",
        }

    # Voice activity: a frame is speech if it sits above the noise floor + margin.
    noise_floor_db = float(np.percentile(db, NOISE_FLOOR_PCT))
    speech_fraction = float(np.mean(db >= (noise_floor_db + VAD_MARGIN_DB)))
    speech_seconds = speech_fraction * duration_s
    if speech_seconds < MIN_SPEECH_SECONDS or speech_fraction < MIN_SPEECH_FRACTION:
        return {
            "duration_s": duration_s,
            "level_range_db": level_range_db,
            "speech_seconds": speech_seconds,
            "speech_fraction": speech_fraction,
            "ok": False,
            "reason": "not_enough_speech",
        }

    return {
        "duration_s": duration_s,
        "level_range_db": level_range_db,
        "speech_seconds": speech_seconds,
        "speech_fraction": speech_fraction,
        "ok": True,
        "reason": None,
    }


def _envelope_db(samples, sample_rate):
    """Smoothed amplitude envelope in dBFS, one value every ENVELOPE_HOP_S."""
    n = max(1, int(round(sample_rate * ENVELOPE_FRAME_S)))
    hop = max(1, int(round(sample_rate * ENVELOPE_HOP_S)))
    if samples.size < n:
        return np.array([-240.0])
    n_frames = 1 + (samples.size - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(n_frames)[:, None]
    rms = np.sqrt(np.mean(samples[idx] ** 2, axis=1))
    env = 20.0 * np.log10(rms + 1e-12)
    kernel = np.ones(SMOOTH_FRAMES) / SMOOTH_FRAMES
    return np.convolve(env, kernel, mode="same")


def _count_nuclei(env):
    """Count syllable nuclei: local maxima above the speech level, >= 120 ms apart."""
    noise_floor_db = float(np.percentile(env, NOISE_FLOOR_PCT))
    active = env >= (noise_floor_db + VAD_MARGIN_DB)
    if int(active.sum()) < 3:
        return 0
    threshold_db = float(np.median(env[active])) + PEAK_MARGIN_DB

    hop_frames = max(1, int(round(PEAK_MIN_GAP_S / ENVELOPE_HOP_S)))
    count = 0
    last_peak = -hop_frames  # so the very first peak can count
    for i in range(1, len(env) - 1):
        if i - last_peak < hop_frames:
            continue
        if env[i] >= env[i - 1] and env[i] > env[i + 1] and env[i] >= threshold_db:
            count += 1
            last_peak = i
    return count


def _pitch_spread_st(sound):
    """p95 minus p5 of f0 in semitones. Raises FeatureError if unmeasurable."""
    pitch = sound.to_pitch_ac(
        time_step=PITCH_TIME_STEP_S,
        pitch_floor=PITCH_FLOOR_HZ,
        pitch_ceiling=PITCH_CEILING_HZ,
    )
    f0 = np.asarray(pitch.selected_array["frequency"], dtype=float)
    voiced = f0[f0 > 0]
    if voiced.size < MIN_VOICED_FRAMES:
        raise FeatureError("pitch_unmeasurable")
    p5, p95 = np.percentile(voiced, [LEVEL_LOW_PCT, LEVEL_HIGH_PCT])
    p5 = max(float(p5), 1e-9)
    p95 = max(float(p95), 1e-9)
    return float(12.0 * np.log2(p95 / p5))


def extract_features(sound, gates):
    """Measure the four features (D9). Needs the gates of the SAME sound.

    Raises FeatureError with an abstain reason when a feature cannot be measured.
    """
    sound = as_mono(sound)
    samples = np.asarray(sound.values, dtype=float).reshape(-1)
    sample_rate = float(sound.sampling_frequency)

    # 1. pitch spread, via parselmouth (fast; pyin was too slow - decision D9)
    pitch_spread_st = _pitch_spread_st(sound)

    # 2. pause share, straight from the voice-activity gate
    pause_share = float(1.0 - gates["speech_fraction"])

    # 3. speech rate = syllable nuclei per second of speech
    speech_seconds = max(float(gates["speech_seconds"]), 1e-9)
    env = _envelope_db(samples, sample_rate)
    speech_rate = float(_count_nuclei(env) / speech_seconds)

    # 4. overall energy in dBFS
    rms = float(np.sqrt(np.mean(samples ** 2))) if samples.size else 0.0
    energy_db = float(20.0 * np.log10(rms + 1e-12))

    return {
        "pitch_spread_st": pitch_spread_st,
        "pause_share": pause_share,
        "speech_rate": speech_rate,
        "energy_db": energy_db,
    }
