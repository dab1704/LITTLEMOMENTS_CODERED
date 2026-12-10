"""analyse_clip(): the one function Debangshu's /voice endpoint will call.

Exact contract (agreed 11 Dec 2026):

    analyse_clip(audio_path, baseline_clips, language=None) -> dict

    {
      "usable":           bool      True only when every gate and the baseline passed
      "abstain_reason":   str|None  why we abstained, None when usable
      "duration_s":       float     measured length of the clip
      "features":         dict      the four features, {} when they were not measured
      "z":                dict      plain z per feature, {} when there is no baseline
      "p_voice_concern":  float|None  D12 score, None when we abstained
      "top_movers":       list      feature names, biggest contribution to p first
      "engine":           str       "voice_v2"
    }

Rules:
  * The WAV is 16 kHz mono (Debangshu converts with ffmpeg and deletes it).
  * Abstain is never a low score: a failure returns usable=False and a reason.
  * language is kept for signature compatibility and is intentionally unused (D13).
  * No database, no network, no imports from backend.db / main / loop / auth /
    safety (checked by a test).
"""

from __future__ import annotations

from .audio import (
    ENGINE,
    FeatureError,
    as_mono,
    extract_features,
    load_sound,
    measure_gates,
)
from .baseline import (
    baseline_stats,
    compute_z,
    concern_p,
    concern_raw,
    ordered_movers,
    signed_z,
)

# Every abstain reason this function can return. Useful for tests and for logs.
ABSTAIN_REASONS = (
    "unreadable_audio",
    "duration_under_15s",
    "level_range_under_10db",
    "not_enough_speech",
    "pitch_unmeasurable",
    "analysis_error",
    "baseline_below_5_clips",
)


def _empty_result(duration_s=0.0):
    return {
        "usable": False,
        "abstain_reason": None,
        "duration_s": float(duration_s),
        "features": {},
        "z": {},
        "p_voice_concern": None,
        "top_movers": [],
        "engine": ENGINE,
    }


def analyse_clip(audio_path, baseline_clips, language=None):
    """Measure one clip against her own baseline. See the module docstring."""
    # language is deliberately unused (decision D13): the four features are
    # language independent, so Kannada, Hindi and English clips behave the same.
    del language

    result = _empty_result()

    try:
        sound = as_mono(load_sound(audio_path))
    except Exception:
        # Unreadable or missing file: abstain, never guess.
        result["abstain_reason"] = "unreadable_audio"
        return result

    gates = measure_gates(sound)
    result["duration_s"] = float(gates["duration_s"])
    if not gates["ok"]:
        result["abstain_reason"] = gates["reason"]
        return result

    try:
        features = extract_features(sound, gates)
    except FeatureError as exc:
        result["abstain_reason"] = exc.reason
        return result
    except Exception:
        # Anything unexpected means we cannot measure her honestly.
        result["abstain_reason"] = "analysis_error"
        return result

    # The audio was measured fine. From here on the only possible failure is
    # "no baseline yet", and we still hand back the features we did measure.
    result["features"] = features

    stats = baseline_stats(baseline_clips)
    if stats is None:
        result["abstain_reason"] = "baseline_below_5_clips"
        return result

    z = compute_z(features, stats)
    signed = signed_z(z)
    raw = concern_raw(signed)

    result["usable"] = True
    result["abstain_reason"] = None
    result["z"] = z
    result["p_voice_concern"] = concern_p(raw)
    result["top_movers"] = ordered_movers(signed)
    return result
