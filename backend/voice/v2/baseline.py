"""Baseline statistics and the concern score (decisions D11 and D12).

Everything here is a pure function on plain dicts. No parselmouth, no database,
no network. It must NOT import backend.db, backend.main, backend.loop,
backend.auth or backend.safety (checked by a test).

D11 - baseline:
  * median and MAD of HER OWN usable clips, caller passes the last 56 days
  * at least 5 usable clips, else abstain
  * z is clipped at +/-5
  * MAD floor = max(MAD, 10% of |median|, 1e-6)
  * once she has 5 non-low clips, only clips with p < 0.6 build the baseline,
    so a low period is not absorbed into her normal

D12 - concern score:
  raw   = 0.25 * (-z_pitch + z_pause - z_rate - z_energy)   (= mean signed z)
  p     = sigmoid(raw - 0.6)
  A mean signed z of about 1.0 gives p of about 0.6.
"""

from __future__ import annotations

import math

FEATURES = ("pitch_spread_st", "pause_share", "speech_rate", "energy_db")

# Which direction of each feature means "concern". +1 = higher is worse.
CONCERN_SIGN = {
    "pitch_spread_st": -1.0,   # flatter voice  -> concern
    "pause_share": +1.0,       # more pauses    -> concern
    "speech_rate": -1.0,       # slower speech  -> concern
    "energy_db": -1.0,         # quieter        -> concern
}

LOW_P = 0.6            # a clip with p >= 0.6 is a "low" clip
P_OFFSET = 0.6         # D12: p = sigmoid(raw - 0.6)
RAW_SCALE = 0.25       # D12: raw = 0.25 * sum(signed z) = mean signed z
Z_CLIP = 5.0           # D11: z clipped at +/-5
MIN_BASELINE_CLIPS = 5
MAD_FLOOR_RATIO = 0.10  # D11: MAD floor also at least 10% of |median|
MAD_FLOOR_MIN = 1e-6


def _finite_number(value):
    """True when value is a real, finite number (bool does not count)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


def clip_features(clip):
    """The four features of a clip, or None when anything is missing/broken."""
    if not isinstance(clip, dict):
        return None
    features = clip.get("features")
    if not isinstance(features, dict):
        return None
    out = {}
    for name in FEATURES:
        value = features.get(name)
        if not _finite_number(value):
            return None
        out[name] = float(value)
    return out


def is_usable_clip(clip):
    """usable == True and all four features measurable."""
    if not isinstance(clip, dict) or clip.get("usable") is not True:
        return False
    return clip_features(clip) is not None


def clip_concern(clip):
    """p_voice_concern of a clip, 0.0 when it is missing (treated as not low)."""
    if not isinstance(clip, dict):
        return 0.0
    value = clip.get("p_voice_concern")
    if not _finite_number(value):
        return 0.0
    return float(value)


def baseline_set(clips):
    """The clips that build her baseline (D11), or None when there are fewer than 5.

    While she has fewer than 5 non-low usable clips every usable clip counts;
    after that only clips with p below 0.6 count.
    """
    usable = [c for c in (clips or []) if is_usable_clip(c)]
    if len(usable) < MIN_BASELINE_CLIPS:
        return None
    non_low = [c for c in usable if clip_concern(c) < LOW_P]
    if len(non_low) >= MIN_BASELINE_CLIPS:
        return non_low
    return usable


def median(values):
    """Median of a non-empty list."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return float(ordered[mid])
    return float(ordered[mid - 1] + ordered[mid]) / 2.0


def mad(values, center):
    """Median absolute deviation around center."""
    return median([abs(v - center) for v in values])


def mad_floor(center, mad_value):
    """D11: floor = max(MAD, 10% of |median|, 1e-6). Never divide by zero."""
    return max(float(mad_value), MAD_FLOOR_RATIO * abs(float(center)), MAD_FLOOR_MIN)


def baseline_stats(clips):
    """Per-feature {"median", "floor"} from the baseline clips. None when too few."""
    chosen = baseline_set(clips)
    if chosen is None:
        return None
    stats = {}
    for name in FEATURES:
        values = [clip_features(c)[name] for c in chosen]
        center = median(values)
        stats[name] = {
            "median": center,
            "floor": mad_floor(center, mad(values, center)),
        }
    return stats


def compute_z(features, stats):
    """z = (value - median) / floor, clipped at +/-5 (D11)."""
    z = {}
    for name in FEATURES:
        raw = (float(features[name]) - stats[name]["median"]) / stats[name]["floor"]
        z[name] = float(max(-Z_CLIP, min(Z_CLIP, raw)))
    return z


def signed_z(z):
    """Turn plain z into "how much does this feature worry us" (+ is worse)."""
    return {name: CONCERN_SIGN[name] * float(z[name]) for name in FEATURES}


def concern_raw(signed):
    """D12: raw = 0.25 * sum(signed z), which is the mean signed z."""
    return RAW_SCALE * sum(signed[name] for name in FEATURES)


def sigmoid(value):
    """Numerically safe logistic function."""
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def concern_p(raw):
    """D12: p_voice_concern = sigmoid(raw - 0.6)."""
    return float(sigmoid(raw - P_OFFSET))


def ordered_movers(signed):
    """All four feature names, biggest contribution to p first."""
    return sorted(FEATURES, key=lambda name: signed[name], reverse=True)
