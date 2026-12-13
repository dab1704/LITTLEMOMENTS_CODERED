"""Settings read from environment variables."""
import os


def demo_mode(env=os.environ):
    return env.get("MINDMOM_DEMO") == "1"


def allowed_origins(env=os.environ):
    """Websites that may call the API: ALLOWED_ORIGINS, comma-separated. Unset = any (local development)."""
    origins = [o.strip().rstrip("/") for o in env.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
    return origins or ["*"]


def escalate_minutes(env=os.environ):
    """EMERGENCY alerts: minutes "open" before escalating. MONITOR never escalates."""
    return int(env.get("ESCALATE_AFTER_MINUTES") or (1 if demo_mode(env) else 10))


def escalate_refer_hours(env=os.environ):
    """REFER alerts: hours "open" before escalating."""
    return int(env.get("ESCALATE_REFER_HOURS") or 24)


DEMO_MODE = demo_mode()
ESCALATE_AFTER_MINUTES = escalate_minutes()
ESCALATE_REFER_HOURS = escalate_refer_hours()
SESSION_HOURS = 12          # staff log in again after this
MAX_PIN_ATTEMPTS = 5
LOCK_MINUTES = 5
