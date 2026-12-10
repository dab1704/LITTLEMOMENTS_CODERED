"""Keyword safety gate. This runs BEFORE any AI."""
import unicodedata
from pathlib import Path

import yaml

from backend.safety.rules import LEVELS, combine

KEYWORDS_DIR = Path(__file__).parent / "keywords"


def normalise(text):
    """Make typed text and keywords look the same before comparing."""
    text = unicodedata.normalize("NFC", text or "").lower()
    # "don't" and "dont" should match
    text = text.replace("'", "").replace("’", "")
    cleaned = []
    for char in text:
        kind = unicodedata.category(char)
        if kind == "Cf":              # invisible joiners used in Kannada typing
            continue
        if kind.startswith("P"):      # punctuation becomes a space
            char = " "
        cleaned.append(char)
    # collapse repeated spaces and new lines, and strip the ends
    return " ".join("".join(cleaned).split())


def load_keywords(folder=KEYWORDS_DIR):
    """Read every .yaml file in the folder (one file per language).

    Returns a list of (level, original phrase, normalised phrase).
    """
    keywords = []
    for file in sorted(folder.glob("*.yaml")):
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        for key, phrases in data.items():
            if key == "reviewed":
                continue
            # a typo like "Emergency:" must stop the app, not be skipped
            if key not in LEVELS:
                raise ValueError(f"{file.name}: unknown level {key!r}")
            keywords += [(key, phrase, normalise(phrase)) for phrase in phrases]
    # a gate with no phrases would call everything ROUTINE
    if not keywords:
        raise ValueError(f"no safety phrases found in {folder}")
    return keywords


KEYWORDS = load_keywords()


def check_text(text):
    """Return {"level": ..., "matched": [...]} for one diary entry."""
    clean = normalise(text)
    found = [(level, phrase) for level, phrase, key in KEYWORDS if key in clean]
    return {
        "level": combine([level for level, _ in found]),
        "matched": [phrase for _, phrase in found],
    }
