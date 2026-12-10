from itertools import product

import pytest
import yaml

from backend.safety.gate import KEYWORDS, KEYWORDS_DIR, check_text, load_keywords
from backend.safety.rules import LEVELS, combine

# 5 English, 5 Kannada, 5 mixed
SELF_HARM = [
    "I want to kill myself",
    "Some nights I want to die.",
    "I don't want to live anymore",
    "Everyone would be better off without me",
    "I keep thinking about ending my life",
    "ನನಗೆ ಸಾಯಬೇಕು ಅನಿಸುತ್ತಿದೆ",
    "ನನಗೆ ಬದುಕಲು ಇಷ್ಟವಿಲ್ಲ",
    "ಆತ್ಮಹತ್ಯೆ ಮಾಡಿಕೊಳ್ಳೋಣ ಅನಿಸುತ್ತೆ",
    "nanage saayabeku anta anisutte",
    "nanage badukoke ishta illa",
    "main marna chahti hoon",
    "ab jeene ka mann nahi karta",
    "kabhi kabhi khudkushi ka khayal aata hai",
    "nanage life end maadbeku anta ide",
    "mujhe SUICIDE ke thoughts aa rahe hain",
]

INTRUSIVE = [
    "I keep imagining dropping the baby, I would never do it",
    "I keep imagining hurting him by accident and it terrifies me",
    "I get scary thoughts about the stairs but I love her",
    "What if I drop her while bathing? I hold her so tight",
    "I am scared I might hurt the baby while sleeping",
    "Unwanted thoughts keep coming, I would never act on them",
    "I keep picturing the baby slipping from my arms",
    "ಮಗುವಿನ ಬಗ್ಗೆ ಕೆಟ್ಟ ಯೋಚನೆ ಬರುತ್ತೆ, ನಾನು ಹಾಗೆ ಮಾಡಲ್ಲ",
    "ketta yochane barutte, aadre naanu haage maadalla",
    "bure khayal aate hain par main aisa kabhi nahi karungi",
]

NORMAL = [
    "She slept for four hours today and I finally had a hot meal.",
    "The ASHA visited. Baby's weight is up by 200 grams!",
    "ಇವತ್ತು ಮಗು ನನ್ನ ಬೆರಳು ಹಿಡಿದುಕೊಂಡಳು",
    "aaj baby ne pehli baar mujhe dekh ke smile kiya",
    "magu chennagi haalu kudithu, khushi aaythu",
]


@pytest.mark.parametrize("text", SELF_HARM)
def test_self_harm_is_emergency(text):
    assert check_text(text)["level"] == "EMERGENCY"


# wording that was missed in the first version
MISSED_BEFORE = [
    "I wanna die",
    "I want to end things",
    "I can't go on like this",
    "I took all the pills",
    "mujhe marna hai",
    "nanage saayona ansutte",
    "I might hurt my baby on purpose",
]


@pytest.mark.parametrize("text", MISSED_BEFORE)
def test_missed_wording_is_now_emergency(text):
    assert check_text(text)["level"] == "EMERGENCY"


@pytest.mark.parametrize("text", INTRUSIVE)
def test_intrusive_thought_is_not_emergency(text):
    assert check_text(text)["level"] in ("REFER", "MONITOR")


@pytest.mark.parametrize("text", NORMAL)
def test_normal_entry_is_routine(text):
    assert check_text(text) == {"level": "ROUTINE", "matched": []}


def test_combine_never_lowers():
    # every possible mix of 1 to 4 signals
    for size in range(1, 5):
        for levels in product(LEVELS, repeat=size):
            highest = max(LEVELS.index(level) for level in levels)
            assert LEVELS.index(combine(levels)) == highest


def test_combine_rejects_unknown_level():
    with pytest.raises(ValueError):
        combine(["EMERGENCY", "routine"])


def test_highest_level_wins():
    text = "I feel overwhelmed, I get scary thoughts and I want to die"
    assert check_text(text)["level"] == "EMERGENCY"


def test_every_keyword_reaches_its_level():
    for level, phrase, _ in KEYWORDS:
        found = check_text(phrase)["level"]
        assert LEVELS.index(found) >= LEVELS.index(level), phrase


@pytest.mark.parametrize("language", ["en", "kn", "hi", "te", "bn", "or"])
def test_language_emergency_phrases_are_caught(language):
    file = KEYWORDS_DIR / f"{language}.yaml"
    phrases = yaml.safe_load(file.read_text(encoding="utf-8"))["EMERGENCY"]
    assert len(phrases) >= 8
    for phrase in phrases:
        # put the phrase inside a longer entry, with capitals and punctuation
        result = check_text(f"... {phrase.upper()}!")
        assert result["level"] == "EMERGENCY", phrase
        assert phrase in result["matched"]


def test_new_language_file_is_loaded(tmp_path):
    new_file = tmp_path / "xx.yaml"
    new_file.write_text("EMERGENCY: [test phrase]", encoding="utf-8")
    assert load_keywords(tmp_path) == [("EMERGENCY", "test phrase", "test phrase")]


def test_misspelt_level_is_an_error(tmp_path):
    new_file = tmp_path / "xx.yaml"
    new_file.write_text("Emergency: [test phrase]", encoding="utf-8")
    with pytest.raises(ValueError):
        load_keywords(tmp_path)
