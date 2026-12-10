"""How many days since the mother left hospital."""
import logging

from backend.db import now

log = logging.getLogger(__name__)
_warned = False      # so the fallback is logged once, not on every clip


def days_postpartum(mother, today=None):
    """Days since discharge_date, or since she was first added if we have no date."""
    global _warned
    today = today or now().date()
    start = mother.discharge_date
    if start is None:
        if not _warned:
            log.warning("No discharge_date: using created_at as a fallback")
            _warned = True
        start = mother.created_at.date()
    return (today - start).days
