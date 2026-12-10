"""MindMom voice channel, version 2.

Two pure functions, exactly as agreed:

    analyse_clip(audio_path, baseline_clips, language=None) -> dict
    should_voice_monitor(clips, days_postpartum, now=None) -> dict

Both work on plain dicts. Neither touches the database, the network, or
backend.db / backend.main / backend.loop / backend.auth / backend.safety.

See README.md in this folder for the full hand-off: signatures, thresholds,
abstain reasons, the clip dictionary, and the exact wording to use when
talking about this feature ("voice change from her own baseline, a pilot
signal" - never "detects depression").
"""

from .analyse import analyse_clip
from .monitor import should_voice_monitor

__all__ = ["analyse_clip", "should_voice_monitor"]
