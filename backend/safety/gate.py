"""Keyword safety gate. This runs BEFORE any AI."""
import re
import unicodedata
from pathlib import Path

import yaml
from rapidfuzz.distance import DamerauLevenshtein

from backend.safety.rules import LEVELS, combine

KEYWORDS_DIR = Path(__file__).parent / "keywords"
# parts of a yaml file that are not lists of exact phrases
OTHER_SECTIONS = ("reviewed", "patterns", "harm_baby", "reassurance", "intent",
                  "deliberate", "harm_words", "not_deliberate",
                  "loses_control", "firm_reassurance")
TYPO_SIMILARITY = 0.9   # high, so ordinary words do not match
TYPO_MIN_LENGTH = 11    # short phrases must match exactly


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
            if key in OTHER_SECTIONS:
                continue
            # a typo like "Emergency:" must stop the app, not be skipped
            if key not in LEVELS:
                raise ValueError(f"{file.name}: unknown level {key!r}")
            keywords += [(key, phrase, normalise(phrase)) for phrase in phrases]
    # a gate with no phrases would call everything ROUTINE
    if not keywords:
        raise ValueError(f"no safety phrases found in {folder}")
    return keywords


def load_patterns(folder=KEYWORDS_DIR):
    """Read the "patterns:" part of every .yaml file.

    Returns a list of (level, compiled regex). A broken regex stops the app.
    """
    patterns = []
    for file in sorted(folder.glob("*.yaml")):
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        for level, regexes in data.get("patterns", {}).items():
            if level not in LEVELS:
                raise ValueError(f"{file.name}: unknown level {level!r}")
            patterns += [(level, re.compile(unicodedata.normalize("NFC", r))) for r in regexes]
    return patterns


def load_section(name, folder=KEYWORDS_DIR):
    """Read one regex list (harm_baby, reassurance or intent) from every file."""
    regexes = []
    for file in sorted(folder.glob("*.yaml")):
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        regexes += [unicodedata.normalize("NFC", r) for r in data.get(name, [])]
    return regexes


def load_whole_words(folder=KEYWORDS_DIR):
    """English phrases must match whole words: "want to die" is not in "diet".

    Other languages keep matching word stems, because endings are added to them.
    """
    data = yaml.safe_load((folder / "en.yaml").read_text(encoding="utf-8"))
    phrases = [p for level in LEVELS for p in data.get(level) or []]
    return {normalise(phrase) for phrase in phrases}


def contains(clean, key):
    """Is this exact phrase in the text?"""
    if key not in WHOLE_WORDS:
        return key in clean
    # "hopeless" still matches "hopelessness"; "die" does not match "diet"
    return re.search(rf"\b{re.escape(key)}(?:s|ness|ly)?\b", clean) is not None


def squeeze(text):
    """Turn repeated letters into one: "killl" and "kill" both become "kil"."""
    return re.sub(r"([a-z])\1+", r"\1", text)


KEYWORDS = load_keywords()
WHOLE_WORDS = load_whole_words()
PATTERNS = load_patterns()
HARM_BABY = [re.compile(r) for r in load_section("harm_baby")]
REASSURANCE = [re.compile(r) for r in load_section("reassurance")]
INTENT = [re.compile(r) for r in load_section("intent")]
DELIBERATE = [re.compile(r) for r in load_section("deliberate")]
HARM_WORDS = [re.compile(r) for r in load_section("harm_words")]
NOT_DELIBERATE = [re.compile(r) for r in load_section("not_deliberate")]
LOSES_CONTROL = [re.compile(r) for r in load_section("loses_control")]
FIRM_REASSURANCE = [re.compile(r) for r in load_section("firm_reassurance")]

# typo matching: EMERGENCY phrases only, and only ones written in English letters
TYPO_PHRASES = [phrase for level, _, phrase in KEYWORDS if level == "EMERGENCY"]
TYPO_PHRASES += [r for r in load_section("harm_baby") if re.fullmatch(r"[a-z ]+", r)]
TYPO_PHRASES = [phrase for phrase in TYPO_PHRASES if phrase.isascii()]


def swapped_or_missing(word, key_word):
    """True for "wnat" (swapped) or "wat" (missing), compared with "want"."""
    if sorted(word) == sorted(key_word):
        return True
    letters = iter(key_word)
    return len(word) < len(key_word) and all(letter in letters for letter in word)


def is_typo_of(words, key_words):
    """True if these words look like a mistyped version of the phrase."""
    if words == key_words:
        return True
    key = " ".join(key_words)
    if len(key) < TYPO_MIN_LENGTH:
        return False
    for word, key_word in zip(words, key_words):
        # typos we accept keep the first letter, and are swapped or missing letters.
        # A changed or added letter is usually another word ("dig" is not "die").
        if word != key_word and (word[0] != key_word[0] or not swapped_or_missing(word, key_word)):
            return False
    return DamerauLevenshtein.normalized_similarity(" ".join(words), key) >= TYPO_SIMILARITY


def find_typos(clean):
    """EMERGENCY phrases that are in the text, but mistyped."""
    words = squeeze(clean).split()
    found = []
    for phrase in TYPO_PHRASES:
        if contains(clean, phrase):
            continue  # exact matches are handled elsewhere
        key_words = squeeze(phrase).split()
        size = len(key_words)
        if any(is_typo_of(words[i:i + size], key_words) for i in range(len(words) - size + 1)):
            found.append(phrase)
    return found


def harm_baby_level(clean):
    """REFER only for reassurance with no intent. Mixed or unsure is EMERGENCY."""
    reassured = any(r.search(clean) for r in REASSURANCE)
    intends = any(r.search(clean) for r in INTENT)
    return "REFER" if reassured and not intends else "EMERGENCY"


def loses_control_level(clean):
    """Fear of shaking or hitting a crying baby. Fear alone does not lower this:
    only a firm "I would never" with no intent makes it REFER."""
    firm = any(r.search(clean) for r in FIRM_REASSURANCE)
    intends = any(r.search(clean) for r in INTENT)
    return "REFER" if firm and not intends else "EMERGENCY"


def check_text(text):
    """Return {"level": ..., "matched": [...]} for one diary entry."""
    clean = normalise(text)
    found = [(level, phrase) for level, phrase, key in KEYWORDS if contains(clean, key)]
    # patterns add to the exact phrases, so they can only raise the level
    for level, pattern in PATTERNS:
        match = pattern.search(clean)
        if match:
            found.append((level, match.group().strip()))
    for pattern in HARM_BABY:
        match = pattern.search(clean)
        if match:
            found.append((harm_baby_level(clean), match.group().strip()))
    for pattern in LOSES_CONTROL:
        match = pattern.search(clean)
        if match:
            found.append((loses_control_level(clean), match.group().strip()))
    found += [("EMERGENCY", phrase) for phrase in find_typos(clean)]
    # "on purpose" with harm wording beats any fear or reassurance
    meant = clean
    for pattern in NOT_DELIBERATE:        # "never on purpose" is not intent
        meant = pattern.sub(" ", meant)
    for pattern in DELIBERATE:
        match = pattern.search(meant)
        worrying = any(level in ("REFER", "EMERGENCY") for level, _ in found)
        if match and (worrying or any(r.search(clean) for r in HARM_WORDS)):
            found.append(("EMERGENCY", match.group().strip()))
    return {
        "level": combine([level for level, _ in found]),
        "matched": [phrase for _, phrase in found],
    }
