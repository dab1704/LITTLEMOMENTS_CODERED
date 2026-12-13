"""What a mother talked about on the Talk screen, counted from TalkListen. For staff only.

Counts and dates only: no text, no audio, no transcript exists here to show. These numbers are context.
Nothing reads them for a level, the queue order or an alert.
"""
from datetime import timedelta

from sqlalchemy import select

from backend.db import TalkListen, now

DAYS = 14
LEFT_OUT = ("neutral", "unclear")      # not a topic worth a chip


def talk_topics(session, mother_id, when=None):
    """{"days": 14, "counts": {intent: n}, "total": all Talk clips, "latest": date of the newest or None}."""
    when = when or now()
    rows = session.scalars(select(TalkListen).where(
        TalkListen.mother_id == mother_id, TalkListen.source == "talk",
        TalkListen.created_at > when - timedelta(days=DAYS), TalkListen.created_at <= when)).all()
    counts = {}
    for row in rows:
        if row.heard and row.intent and row.intent not in LEFT_OUT:
            counts[row.intent] = counts.get(row.intent, 0) + 1
    latest = max((row.created_at for row in rows), default=None)
    return {"days": DAYS, "counts": dict(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))),
            "total": len(rows), "latest": latest.date().isoformat() if latest else None}
