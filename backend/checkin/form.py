"""The EPDS form as the app shows it: wording and options, never points."""
import logging
from pathlib import Path

import yaml

FOLDER = Path(__file__).parent
LANGUAGES = ("en", "kn")
log = logging.getLogger("uvicorn.error")   # shows up in the server window


def public_form(lang):
    """Return the form for one language, or None if its wording is not ready."""
    path = FOLDER / f"epds_{lang}.yaml"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    if "TODO" in text:             # placeholder text must never reach a mother
        return None
    data = yaml.safe_load(text)
    # pick only these fields, so scoring details cannot leak
    return {
        "language": lang,
        "instructions": data["instructions"],
        "stem": data["stem"],
        "items": [
            {"number": item["number"], "text": item["text"], "options": item["options"]}
            for item in data["items"]
        ],
        "source": data["source"],
        "attribution_required": True,
    }


def log_available_languages():
    """Run at startup, so a missing translation is noticed early."""
    ready = [lang for lang in LANGUAGES if public_form(lang)]
    pending = [lang for lang in LANGUAGES if lang not in ready]
    log.info("EPDS languages available: %s", ", ".join(ready) or "none")
    if pending:
        log.warning("EPDS wording pending: %s", ", ".join(pending))
