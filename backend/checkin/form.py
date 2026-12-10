"""The EPDS form as the app shows it: wording and options, never points."""
import logging
from pathlib import Path

import yaml

FOLDER = Path(__file__).parent
LANGUAGES = ("en", "kn")
DRAFT_LABEL = "Team translation, not yet validated"
log = logging.getLogger("uvicorn.error")   # shows up in the server window


def read_form(name):
    """Return the form fields from one file, or None if it is not ready."""
    path = FOLDER / name
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    if "TODO" in text:             # placeholder text must never reach a mother
        return None
    data = yaml.safe_load(text)
    # pick only these fields, so scoring details cannot leak
    return {
        "language": data.get("language"),
        "instructions": data["instructions"],
        "stem": data["stem"],
        "items": [
            {"number": item["number"], "text": item["text"], "options": item["options"]}
            for item in data["items"]
        ],
        "source": data["source"],
        "attribution_required": True,
    }


def public_form(lang):
    """The form to show for one language, or None."""
    form = read_form(f"epds_{lang}.yaml")
    if form:
        return {**form, "language": lang}
    # Kannada only: until validated wording arrives, serve our labelled draft
    draft = read_form("epds_kn_draft.yaml") if lang == "kn" else None
    if draft:
        return {**draft, "language": lang, "validated": False, "label": DRAFT_LABEL}
    return None


def is_provisional(lang):
    """True unless she answered a finished, validated form."""
    form = public_form(lang)
    return form is None or form.get("validated") is False


def log_available_languages():
    """Run at startup, so a missing translation is noticed early."""
    forms = {lang: public_form(lang) for lang in LANGUAGES}
    ready = [lang for lang, form in forms.items() if form and form.get("validated") is not False]
    drafts = [lang for lang, form in forms.items() if form and form.get("validated") is False]
    pending = [lang for lang, form in forms.items() if not form]
    log.info("EPDS languages available: %s", ", ".join(ready) or "none")
    if drafts:
        log.warning("EPDS DRAFT, not validated: %s", ", ".join(drafts))
    if pending:
        log.warning("EPDS wording pending: %s", ", ".join(pending))
