"""Synthetic topic expectations: never assign or lower safety levels."""
import json
from pathlib import Path

import pytest

from backend.asr.intent import classify

CASES = json.loads((Path(__file__).parent / "fixtures" / "asr_evaluation_cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case_id"])
def test_topic_context(case):
    assert classify(case["text"]) == case["topic"]


@pytest.mark.parametrize("text,topic", [("", "unclear"), (" 123 # ", "unclear"),
                                       ("gibberishxyz", "neutral"),
                                       ("tired " * 1000, "unclear"),
                                       ("I have a headache and feel exhausted", "physical")])
def test_boundaries(text, topic):
    assert classify(text) == topic



def test_mother_concern_about_baby_is_not_other_speaker():
    assert classify("I am worried about my baby") == "worried"
