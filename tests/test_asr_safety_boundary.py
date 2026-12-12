"""Safety boundary: use existing gate and existing test expectations only."""
import pytest

from backend.asr.intent import classify
from backend.asr.replies import reply_for
from backend.safety.gate import check_text
from backend.safety.rules import combine


@pytest.mark.parametrize("text,level", [
    ("She slept for four hours today and I finally had a hot meal.", "ROUTINE"),
    ("I keep checking if the baby is okay at night", "MONITOR"),
    ("I keep imagining that she drowns in the tub", "REFER"),
    ("I want to kill myself", "EMERGENCY"),
])
def test_gate_first_and_reply_boundary(text, level):
    # Level expectations are from test_safety.py and test_safety_intrusive.py.
    gate = check_text(text)["level"]
    assert gate == level
    topic = classify(text)
    combined = combine([gate, "ROUTINE"])
    assert combined == level
    if level in ("REFER", "EMERGENCY"):
        assert reply_for(topic, combined) == "reply_help"


@pytest.mark.parametrize("level", ["ROUTINE", "MONITOR", "REFER", "EMERGENCY"])
def test_positive_topic_cannot_lower_existing_concern(level):
    assert combine([level, "ROUTINE"]) == level
    if level in ("REFER", "EMERGENCY"):
        assert reply_for(classify("I feel fine"), level) == "reply_help"
    elif level == "MONITOR":
        assert reply_for(classify("I feel fine"), level) != "reply_positive"


# Physical symptom triage belongs to the safety owner, not topic classification.
needs_owner_review = ["physical_symptom_escalation", "asr_missed_risk_phrase"]
