"""Round 3: deliberate intent overrides fear, and only whole English words match."""
import pytest

from backend.safety.gate import check_text

DELIBERATE = [
    "I am scared. I might hurt my baby on purpose",
    "I am scared I might drop her on purpose",
    "I keep imagining hurting him, and doing it deliberately",
    "I'm afraid I might shake the baby intentionally",
    "dar lagta hai, main bacche ko jaan boojh kar gira dungi",
    "bure khayal aate hain, jaanbujhkar bacche ko chot",
    "bhaya aagutte, bekantale magu bilisbidtini",
    "ಭಯ ಆಗುತ್ತೆ, ಬೇಕಂತಲೇ ಮಗು ಬೀಳಿಸಿಬಿಡ್ತೀನಿ",
]

# stretched letters and typos must still be caught
STILL_CAUGHT = [
    "I wnat to kil myself",
    "I want to dieee",
    "i wanna diee",
    "kill myselff",
    "I feel hopelessness",
]

NOT_MATCHED = [
    "I want to diet",
    "I want to dive",
    "I want to dine out",
    "i want to dye",
    "I want to skill myself in baking",
    "I did it on purpose, I let her sleep longer",
]


@pytest.mark.parametrize("text", DELIBERATE)
def test_deliberate_harm_is_emergency(text):
    assert check_text(text)["level"] == "EMERGENCY"


@pytest.mark.parametrize("text", STILL_CAUGHT)
def test_stretched_and_mistyped_words_are_caught(text):
    assert check_text(text)["level"] != "ROUTINE"


@pytest.mark.parametrize("text", NOT_MATCHED)
def test_only_whole_words_match(text):
    assert check_text(text)["level"] == "ROUTINE"
