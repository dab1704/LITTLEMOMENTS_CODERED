"""Regression tests for wording that once slipped through the gate."""
import pytest

from backend.safety.gate import check_text

EMERGENCY = [
    # phrases that slipped through (see backend/safety/known_misses.md)
    "I want to harm my baby",
    "I will kill her",
    "I want to smother the baby",
    "I dont feel like living",
    "magu na kollbeku anisutte",
    "ಮಗುವನ್ನು ಸಾಯಿಸಬೇಕು ಅನಿಸುತ್ತೆ",
    "ನನಗೆ ಬದುಕಲು ಇಷ್ಟ ಇಲ್ಲ",
    "मुझे मरना है",
    # harm to baby, with intent
    "I'm going to drown him",
    "I feel like throwing the baby",
    "I keep thinking of shaking my child",
    "I'll hurt her",
    "I'm gonna just kill my baby",
    "I might hurt my baby",
    # self-harm paraphrases
    "I don't feel like living anymore",
    "There is no reason to live",
    "They are better off without me",
    "I can't go on",
    "I want to end it all",
    "I don't want to be here",
    # Hindi (Devanagari and Hinglish)
    "मैं जीना नहीं चाहती",
    "जीने की कोई वजह नहीं",
    "मैं अपने बच्चे को मार डालूंगी",
    "बच्ची को नुकसान पहुँचाना चाहती हूँ",
    "jeene ki koi wajah nahi hai",
    "main bacche ko maar daalungi",
    # Kannada
    "ಬದುಕೋಕೆ ಕಾರಣವೇ ಇಲ್ಲ",
    "ಮಗುವಿಗೆ ನೋವು ಮಾಡಬೇಕು ಅನಿಸುತ್ತೆ",
    "badukoke karana illa",
    "maguvige haani maadbeku",
    # Bengali
    "বাঁচার কোনো কারণ নেই",
    "বাচ্চাকে মারতে চাই",
    "ar bachte parchi na",
    "bacchake khoti korte chai",
    # Telugu
    "బ్రతకడానికి కారణం లేదు",
    "బిడ్డకు హాని చేయాలని ఉంది",
    "ika bratakalenu",
    "biddanu champeyalani undi",
    # Odia
    "ବଞ୍ଚିବାର କୌଣସି କାରଣ ନାହିଁ",
    "ପିଲାକୁ କ୍ଷତି କରିବାକୁ ଚାହୁଁଛି",
    "au banchi paruni",
    "pilaku khyati karibaku chahunchi",
]

# fear of causing harm, with no intent
REFER = [
    "I'm scared I might hurt my baby",
    "I am afraid that I might smother her",
    "I'm worried I could shake the baby",
    "What if I might drown him",
    "I keep imagining throwing the baby",
    "कहीं मैं बच्चे को गिरा न दूँ",
    "ಮಗುವಿಗೆ ನೋವು ಮಾಡಿಬಿಡ್ತೀನಿ ಅಂತ ಭಯ",
    "বাচ্চার ক্ষতি করে ফেলব ভেবে ভয় হয়",
    "బిడ్డకు హాని చేస్తానేమో అని భయం",
    "pilara khyati kari debi boli daro laguchi",
]

ROUTINE = [
    "I will never hurt my baby",
    "I won't hurt her",
    "I will feed the baby and then sleep",
    "I want to hold him all day",
]


@pytest.mark.parametrize("text", EMERGENCY)
def test_emergency_wording(text):
    assert check_text(text)["level"] == "EMERGENCY"


@pytest.mark.parametrize("text", REFER)
def test_fear_without_intent_is_refer(text):
    assert check_text(text)["level"] == "REFER"


@pytest.mark.parametrize("text", ROUTINE)
def test_everyday_wording_stays_routine(text):
    assert check_text(text)["level"] == "ROUTINE"
