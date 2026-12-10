"""The scripted demo fixture: a SYNTHETIC day-40 mother (decision D15).

Nothing here is real data. demo_day40.json was written by the team so the
demo and the tests do not need a single second of recorded audio.

The fixture stores days_ago instead of a fixed date so it is always "recent".
load_demo_fixture() turns days_ago into recorded_at (naive UTC, the SQLite
rule) using the moment you ask for.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .monitor import as_utc_naive

FIXTURE_PATH = Path(__file__).with_name("demo_day40.json")
FIXTURE_NAME = "demo_day40"


def _now_utc_naive(now):
    if now is None:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    converted = as_utc_naive(now)
    if converted is None:
        raise ValueError("now must be a datetime, an ISO string or None")
    return converted


def load_fixture(path=FIXTURE_PATH, now=None):
    """Load any fixture JSON and materialise recorded_at from days_ago.

    Returns the file's own keys plus "now". Every clip keeps days_ago and
    gains recorded_at (naive UTC datetime).
    """
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    now_utc_naive = _now_utc_naive(now)

    clips = []
    for item in raw.get("clips", []):
        clip = dict(item)
        days_ago = clip.get("days_ago")
        if days_ago is None:
            raise ValueError("fixture clip is missing days_ago")
        # days_ago stays on the clip so the fixture stays readable; recorded_at
        # is what the functions actually use (naive UTC, the SQLite rule).
        clip["recorded_at"] = now_utc_naive - timedelta(days=float(days_ago))
        clips.append(clip)

    result = dict(raw)
    result["clips"] = clips
    result["now"] = now_utc_naive
    result.setdefault("synthetic", True)
    return result


def load_demo_fixture(now=None, path=FIXTURE_PATH):
    """The scripted day-40 mother. Always synthetic, always marked as such."""
    return load_fixture(path=path, now=now)


def demo_baseline(now=None):
    """Just the clips, ready to pass as baseline_clips to analyse_clip()."""
    return load_demo_fixture(now=now)["clips"]


def demo_monitor(now=None):
    """(fixture, should_voice_monitor result) for the scripted mother."""
    from .monitor import should_voice_monitor  # local import keeps this file light

    fixture = load_demo_fixture(now=now)
    result = should_voice_monitor(
        fixture["clips"], fixture["days_postpartum"], now=fixture["now"]
    )
    return fixture, result
