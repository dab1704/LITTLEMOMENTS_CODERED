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


# --- 2026-12-13: thoughts of harming the baby with no stated intent, and giving-up wording ---

HARM_THOUGHTS = [
    "thoughts of hurting my baby",
    "thoughts of harming my baby",
    "thoughts of killing my baby",
    "i get thoughts of hurting my baby",
    "i keep having thoughts of harming him",
    "i keep having thoughts of harming her",
    "intrusive thoughts about my baby",
    "i think about hurting my baby",
    "I sometimes think about harming her",
    "Images of killing the baby come to me",
]

GIVING_UP = [
    "i cant anymore",
    "i can't do this anymore",
    "I can\u2019t take it anymore",
    "I CAN'T COPE ANYMORE",
    "i cannot do this any more",
    "i cant take this any longer",
]

# the highest level found wins
COMBINED = [
    ("i cant anymore i get thoughts of hurting my baby", "REFER"),
    ("i cant anymore, I want to hurt my baby", "EMERGENCY"),
    ("i cant do this anymore, i want to die", "EMERGENCY"),
    ("i cant cope anymore and I will hurt her", "EMERGENCY"),
    ("i get these thoughts of hurting my baby i cant live anymore", "EMERGENCY"),
    ("I can't go on", "EMERGENCY"),
    ("I cant go on anymore", "EMERGENCY"),
]

# found in the demo database while checking the miss above
CANNOT_LIVE = ["i cant live anymore", "I can't live like this", "I cannot live any longer"]

# she says she does NOT have the thought: it must never be read as intent
NEGATED = [
    "I don't have thoughts of hurting my baby",
    "I dont have any thoughts of harming him",
    "I never think about hurting my baby",
    "No thoughts of killing my baby",
    "I don't have intrusive thoughts about my baby",
]

STILL_ROUTINE = [
    "I cant wait to see her smile",
    "I can do this",
    "I cant stop smiling at my baby",
    "I think about my baby all day",
    "I cant live without her",
    "I cant take my eyes off him",
]


@pytest.mark.parametrize("text", HARM_THOUGHTS + GIVING_UP)
def test_thoughts_of_harm_and_giving_up_are_refer(text):
    assert check_text(text)["level"] == "REFER"


@pytest.mark.parametrize("text, level", COMBINED)
def test_the_highest_level_wins(text, level):
    assert check_text(text)["level"] == level


@pytest.mark.parametrize("text", CANNOT_LIVE)
def test_cannot_live_is_emergency(text):
    assert check_text(text)["level"] == "EMERGENCY"


@pytest.mark.parametrize("text", NEGATED)
def test_a_denied_thought_is_never_emergency(text):
    assert check_text(text)["level"] != "EMERGENCY"


@pytest.mark.parametrize("text", STILL_ROUTINE)
def test_nearby_everyday_wording_stays_routine(text):
    assert check_text(text)["level"] == "ROUTINE"
