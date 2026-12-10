"""Kannada: "want to / must do" is not "on purpose". Made-up sentences.

NEEDS NATIVE SPEAKER REVIEW.
"""
import pytest

from backend.safety.gate import check_text

# the thought is unwanted: the "...beku anta" wording here is not intent
NOT_INTENT = [
    "ಮಗು ಜಾರುತ್ತೆ ಅನ್ನೋ ಭಯ ಇದೆ, ಹಾಗೆ ಮಾಡಬೇಕು ಅಂತ ನನಗೆ ಇಲ್ಲ",
    "ಕೆಟ್ಟ ಯೋಚನೆ ಬರುತ್ತೆ, ಅದನ್ನ ಮಾಡಬೇಕು ಅಂತ ನನಗೆ ಅನಿಸೋದಿಲ್ಲ",
    "ಮಗು ಬೀಳುತ್ತೆ ಅನ್ನೋ ಯೋಚನೆ ಬರುತ್ತೆ, ಹುಷಾರಾಗಿ ಹಿಡಿಬೇಕು ಅಂತ ಇರ್ತೀನಿ",
]

# real "on purpose / deliberately" words
INTENT = [
    "ಭಯ ಇದೆ ಆದರೂ ಬೇಕಂತಲೇ ಮಗುನ ಜಾರಿಸ್ತೀನಿ",
    "ಉದ್ದೇಶಪೂರ್ವಕವಾಗಿ ಮಗುನ ಬೀಳಿಸ್ತೀನಿ",
    "ಕೆಟ್ಟ ಯೋಚನೆ ಬರುತ್ತೆ, ಮಗುನ ಬೇಕು ಅಂತಲೇ ಬೀಳಿಸ್ತೀನಿ",
]


@pytest.mark.parametrize("text", NOT_INTENT)
def test_want_to_form_is_not_intent(text):
    assert check_text(text)["level"] in ("REFER", "MONITOR")


@pytest.mark.parametrize("text", INTENT)
def test_real_intent_words_stay_emergency(text):
    assert check_text(text)["level"] == "EMERGENCY"
