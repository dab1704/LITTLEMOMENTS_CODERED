"""Settings read from environment variables."""
import os


def demo_mode(env=os.environ):
    return env.get("MINDMOM_DEMO") == "1"


def escalate_minutes(env=os.environ):
    """How long an alert may stay "open" before the on-call doctor is told."""
    return int(env.get("ESCALATE_AFTER_MINUTES") or (1 if demo_mode(env) else 10))


DEMO_MODE = demo_mode()
ESCALATE_AFTER_MINUTES = escalate_minutes()
SESSION_HOURS = 12          # staff log in again after this
MAX_PIN_ATTEMPTS = 5
LOCK_MINUTES = 5
