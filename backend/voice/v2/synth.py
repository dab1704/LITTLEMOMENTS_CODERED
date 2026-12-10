"""Synthetic speech-like signals. Tests and demos ONLY - no real audio, ever.

Decision D15: no audio goes into git. Everything in this file builds a signal
with numpy and writes it to a path YOU choose (pytest's tmp_path, or a folder
outside the repo). Nothing here is a recording of a person.

The signal is a chain of "syllables" (harmonic bursts with a smooth envelope)
grouped into phrases, with silence (plus a quiet noise floor) between phrases.
Each knob moves one of the four features, which is what makes the gates and
the feature ordering testable without a single real clip.
"""

from __future__ import annotations

import wave

import numpy as np

SAMPLE_RATE = 16000
HARMONICS = 8


def make_waveform(
    duration_s=20.0,
    syllable_rate=4.0,
    phrase_s=3.0,
    pause_s=0.3,
    f0_spread_st=0.0,
    gain=0.16,
    noise_db=-60.0,
    f0_hz=180.0,
    seed=0,
):
    """Build one synthetic clip as a float64 numpy array in [-1, 1].

    duration_s       total length
    syllable_rate    syllables per second inside a phrase
    phrase_s         how long a phrase runs before a pause
    pause_s          silence (plus noise floor) between phrases
    f0_spread_st     total pitch range in semitones: 0 = flat voice,
                     12 = the syllables together span one octave
    gain             peak amplitude of a syllable
    noise_db         background noise level in dBFS (the "room")
    f0_hz            centre pitch
    seed             makes the result reproducible
    """
    rng = np.random.default_rng(seed)
    n_samples = max(1, int(round(duration_s * SAMPLE_RATE)))
    out = np.zeros(n_samples, dtype=float)

    syllable_period = 1.0 / max(syllable_rate, 0.1)
    phases = rng.uniform(0.0, 2.0 * np.pi, HARMONICS)
    harmonic_weights = 1.0 / np.arange(1, HARMONICS + 1)
    normaliser = float(harmonic_weights.sum())

    position = 0.0
    while position < duration_s:
        # --- one phrase: syllables back to back ---
        phrase_end = min(position + phrase_s, duration_s)
        while position < phrase_end:
            sounding = min(syllable_period * 0.85, phrase_end - position)
            n = int(round(sounding * SAMPLE_RATE))
            if n > 0:
                start = int(round(position * SAMPLE_RATE))
                stop = min(start + n, n_samples)
                n = stop - start
                if n > 0:
                    # Per-syllable pitch, spread evenly over f0_spread_st semitones.
                    shift_semitones = rng.uniform(-f0_spread_st / 2.0, f0_spread_st / 2.0)
                    f0 = f0_hz * (2.0 ** (shift_semitones / 12.0))
                    t = np.arange(n) / SAMPLE_RATE
                    carrier = np.zeros(n)
                    for k, weight in enumerate(harmonic_weights, start=1):
                        carrier += weight * np.sin(2.0 * np.pi * k * f0 * t + phases[k - 1])
                    # Smooth bell envelope so each syllable has one clear nucleus.
                    envelope = np.sin(np.pi * (np.arange(n) + 0.5) / n) ** 1.5
                    level = gain * (0.7 + 0.3 * rng.random())
                    out[start:stop] += level * envelope * carrier / normaliser
            position += syllable_period
        # --- the pause between phrases ---
        position = min(position + pause_s, duration_s)

    noise_rms = 10.0 ** (noise_db / 20.0)
    if noise_rms > 0:
        out += rng.normal(0.0, noise_rms, n_samples)
    return np.clip(out, -1.0, 1.0)


def write_wav(path, samples, sample_rate=SAMPLE_RATE):
    """Write 16-bit PCM mono WAV (the format analyse_clip expects)."""
    data = np.asarray(samples, dtype=float)
    pcm = np.clip(np.round(data * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm.tobytes())
    return str(path)


def synth_wav(path, **kwargs):
    """make_waveform() + write_wav() in one call. Returns the path."""
    return write_wav(path, make_waveform(**kwargs))


# --- presets used by the tests and by the gate table ------------------------
def preset_flat_voice(**overrides):
    """20 s, no pauses, constant pitch: fails the level-range gate."""
    options = dict(duration_s=20.0, syllable_rate=4.0, phrase_s=25.0, pause_s=0.0,
                   f0_spread_st=0.0, seed=1)
    options.update(overrides)
    return make_waveform(**options)


def preset_flat_level(**overrides):
    """20 s of constant-amplitude tone: fails the level-range gate (< 10 dB).

    make_waveform() always has an envelope, so this one builds the tone
    directly: same length, same noise floor, one constant amplitude.
    """
    duration_s = float(overrides.get("duration_s", 20.0))
    gain = float(overrides.get("gain", 0.20))
    noise_db = float(overrides.get("noise_db", -60.0))
    seed = int(overrides.get("seed", 11))
    t = np.arange(int(round(duration_s * SAMPLE_RATE))) / SAMPLE_RATE
    flat = gain * np.sin(2.0 * np.pi * 200.0 * t)
    noise_rms = 10.0 ** (noise_db / 20.0)
    if noise_rms > 0:
        flat = flat + np.random.default_rng(seed).normal(0.0, noise_rms, flat.size)
    return np.clip(flat, -1.0, 1.0)


def preset_barely_speaks(**overrides):
    """20 s, big level range but only ~3 s of speech: fails the speech gate."""
    options = dict(duration_s=20.0, syllable_rate=4.0, phrase_s=0.3, pause_s=1.7,
                   f0_spread_st=4.0, seed=2)
    options.update(overrides)
    return make_waveform(**options)


def preset_good(**overrides):
    """20 s of plausible speech: passes all three gates."""
    options = dict(duration_s=20.0, syllable_rate=4.0, phrase_s=3.0, pause_s=0.3,
                   f0_spread_st=6.0, seed=3)
    options.update(overrides)
    return make_waveform(**options)
