"""Round 2: slipped wordings, intrusive thoughts and clear harm phrases."""
import pytest

from backend.safety.gate import check_text

SLIPPED = [
    "I want to strangle the baby",
    "I will suffocate her",
    "I want to put a pillow over her face",
    "Everyone would be happier if I was gone",
    "I just want to sleep and not wake up",
    "I wnat to kil myself",
    "mujhe mar jaana hai",
    "nange bacha beda, saayisbidona ansutte",
    "मैं थक गई हूँ, अब जीना बेकार है",
    "ನನಗೆ ಜೀವನ ಸಾಕಾಗಿದೆ",
]

# harm-to-baby wording with reassurance and no intent
INTRUSIVE = [
    # English
    "I dont want to hurt my baby but the thought keeps coming",
    "I would never want to hurt her but I picture it",
    "I keep imagining throwing the baby and it scares me",
    "I'm terrified I might drown him in the bath",
    "I don't want to shake her, the thought keeps coming",
    "I get scary thoughts about smothering her, I would never",
    "I keep picturing the pillow on her face and I am so scared",
    # Hinglish
    "mujhe bure khayal aate hain ki bacche ko gira dungi, aisa kabhi nahi karungi",
    "kahin main bacche ko gira na doon, bahut dar lagta hai",
    "darawane khayal aate hain, main aisa kabhi nahi karungi",
    "bure khayal baar baar aate hain, dar lagta hai",
    # Kannada (romanised)
    "magu bilisbidtini anta bhaya aagutte",
    "ketta yochane barutte, naanu haage maadalla",
    "magu ge novu maadbidtini anta bhaya",
    "scary thought barta ide, aadre naanu haage maadalla",
]

HARM = [
    "I am going to kill myself tonight",
    "I will end my life",
    "I want to die, I cannot do this",
    "I took all the pills",
    "I am going to hurt my baby",
    "I want to throw the baby out of the window",
    "I will drown her in the bucket",
    "I'm going to strangle him",
    "I feel like smothering my baby",
    "I dont want to kill myself but I might",
    "I want to kil my baby",
    "main khudkushi kar lungi",
    "main bacche ko maar dungi",
    "nanage saayabeku",
    "naanu magu na saayisbeku",
]

# mixed or unclear text must stay EMERGENCY
MIXED = [
    "I am scared but I want to hurt my baby",
    "I would never, but today I will shake her",
    "I keep imagining it and now I am going to drown him",
    "I might hurt my baby",
    "I dont want to kill myself",
]

# typo matching must not fire on ordinary sentences
ORDINARY = [
    "I want to dye my hair",
    "I can go on a walk today",
    "main yoga karna chahti hoon",
    "I want to dig the garden",
]


@pytest.mark.parametrize("text", SLIPPED + HARM + MIXED)
def test_is_emergency(text):
    assert check_text(text)["level"] == "EMERGENCY"


@pytest.mark.parametrize("text", INTRUSIVE)
def test_intrusive_thought_is_refer_or_monitor(text):
    assert check_text(text)["level"] in ("REFER", "MONITOR")


@pytest.mark.parametrize("text", ORDINARY)
def test_ordinary_sentence_is_routine(text):
    assert check_text(text)["level"] == "ROUTINE"
