"""Decide whether the voice channel may raise a QUIET MONITOR (decisions D4, D6, D7).

Pure function on plain clip dicts. No parselmouth, no database, no network.
It must NOT import backend.db, backend.main, backend.loop, backend.auth or
backend.safety (checked by a test).

D4 - it fires only when ALL of these hold:
  * at least 3 "low" clips (p_voice_concern >= 0.6) in the last 7 CALENDAR days
  * at least 5 usable clips (her baseline exists)
  * days_postpartum above 14 (the blues gate)

D7 - the blues gate stops voice MONITOR for days_postpartum <= 14. It never
    touches the safety gate, EPDS or the check-in.

D6 - this function never closes anything. When it stops firing, Debangshu adds
    the note "voice change no longer present, please review and close" and a
    human closes the alert. low_clip_count == 0 means "no low clip in 7 days".

Datetimes: naive datetimes are treated as UTC, because that is what SQLite
returns. Aware datetimes are converted to UTC first.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from .baseline import LOW_P, MIN_BASELINE_CLIPS

MIN_LOW_CLIPS = 3
WINDOW_DAYS = 7          # 7 CALENDAR days, today included
BLUES_GATE_DAYS = 14     # voice monitor stops at days_postpartum <= 14

ENGINE = "voice_v2"


def as_utc_naive(value):
    """Turn a datetime / ISO string / date into a naive UTC datetime.

    Naive input is taken as UTC (decision D6 / SQLite rule). Missing -> None.
    """
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            value = datetime.fromisoformat(text)
        except ValueError:
            return None
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    if isinstance(value, date):          # a plain date means midnight UTC
        return datetime.combine(value, time.min)
    return None


def _now_utc_naive(now):
    if now is None:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    converted = as_utc_naive(now)
    if converted is None:
        raise ValueError("now must be a datetime, an ISO string or None")
    return converted


def window_start(now_utc_naive, window_days=WINDOW_DAYS):
    """Start of the trailing calendar window: today - (window_days - 1), 00:00 UTC."""
    first_day = now_utc_naive.date() - timedelta(days=window_days - 1)
    return datetime.combine(first_day, time.min)


def low_clips_in_window(clips, now=None):
    """(low_clip_count, usable_count) inside the trailing 7 calendar days.

    A low clip is usable and has p_voice_concern >= 0.6. Clips with no
    recorded_at cannot be placed in the window, so they are not counted as low.
    """
    now_utc_naive = _now_utc_naive(now)
    start = window_start(now_utc_naive)
    low = 0
    usable = 0
    for clip in clips or []:
        if not isinstance(clip, dict) or clip.get("usable") is not True:
            continue
        usable += 1
        if clip_concern_low(clip) is not True:
            continue
        recorded_at = as_utc_naive(clip.get("recorded_at"))
        if recorded_at is None:
            continue
        if start <= recorded_at <= now_utc_naive:
            low += 1
    return low, usable


def clip_concern_low(clip):
    """True when the clip carries p_voice_concern >= 0.6."""
    value = clip.get("p_voice_concern")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return float(value) >= LOW_P


def should_voice_monitor(clips, days_postpartum, now=None):
    """Should the voice channel raise (or keep) a quiet MONITOR?

    Returns exactly:
      {"fire": bool, "reason": str, "low_clip_count": int}

    reason is one of:
      "blues_gate_days_postpartum_le_14"   D7: voice MONITOR stopped on purpose
      "baseline_below_5_usable_clips"      fewer than 5 usable clips
      "low_clips_below_3_in_7_days"        not enough recent low clips
      "3_low_clips_in_7_days"              fire == True
    """
    clips = list(clips or [])
    low, usable = low_clips_in_window(clips, now=now)

    if days_postpartum is None or days_postpartum <= BLUES_GATE_DAYS:
        return {
            "fire": False,
            "reason": "blues_gate_days_postpartum_le_14",
            "low_clip_count": low,
        }
    if usable < MIN_BASELINE_CLIPS:
        return {
            "fire": False,
            "reason": "baseline_below_5_usable_clips",
            "low_clip_count": low,
        }
    if low < MIN_LOW_CLIPS:
        return {
            "fire": False,
            "reason": "low_clips_below_3_in_7_days",
            "low_clip_count": low,
        }
    return {
        "fire": True,
        "reason": "3_low_clips_in_7_days",
        "low_clip_count": low,
    }
