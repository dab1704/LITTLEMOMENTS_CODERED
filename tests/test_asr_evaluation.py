"""Model-free evaluator tests; temporary synthetic WAV data only."""
import json
from pathlib import Path
import wave

import pytest

from tools.evaluate_asr import (critical_terms, edit_distance, evaluate, meaning_preserved,
                                tokens, validate_manifest, word_error)


def wav(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, 16000, 1, "NONE", "not compressed"))
        f.writeframes(value)
    return str(path)


def item(path, case_id="case1", split="development", **extra):
    return dict(case_id=case_id, source="synthetic", speaker_id="speaker1",
                condition="quiet", wav_path=str(path), reference="I have pain",
                split=split, **extra)


def test_wer_operations_and_normalization():
    assert tokens("I CAN'T, sleep!") == ["i", "cannot", "sleep"]
    assert word_error("I have PAIN.", "i have pain")["wer"] == 0
    assert edit_distance(["a", "b", "c"], ["a", "x", "c", "d"]) == 2
    assert word_error("one two", "")["wer"] == 1
    assert word_error("", "")["wer"] is None
    assert word_error("", "one two")["empty_reference_insertions"] == 2


def test_terms_and_explicit_meaning():
    result = critical_terms("I have no pain", "I have pain and worry", ["pain", "worry"])
    assert result == {"reference_count": 1, "recognized_count": 1, "false_insertions": 1}
    assert meaning_preserved("I have no pain", ["no pain"], ["have pain"])
    assert not meaning_preserved("I have pain", ["no pain"], ["have pain"])
    assert not meaning_preserved("my sister has pain", ["I have pain"], [])


def test_abstain_failure_and_sensitive_output():
    cases = [(item("private.wav", "a", critical_terms=["pain"],
                   meaning_required=["no pain"], meaning_forbidden=["have pain"]), Path("private.wav")),
             (item("private2.wav", "b"), Path("private2.wav"))]
    responses = iter([None, TimeoutError("private transcript and path")])
    def recognize(path, language):
        value = next(responses)
        if isinstance(value, Exception):
            raise value
        return value
    report = evaluate(cases, recognize, {"model": "offline"})
    aggregate = report["splits"]["development"]
    assert (aggregate["cases"], aggregate["abstentions"], aggregate["failures"]) == (2, 1, 1)
    assert aggregate["critical_references"] == 1 and aggregate["critical_recognized"] == 0
    assert aggregate["meaning_preserved"] == 0
    assert aggregate["wer"] == 1
    output = json.dumps(report)
    assert "private" not in output and "I have pain" not in output


def test_reversal_and_split_reporting():
    cases = [(item("a.wav", "a", meaning_required=["no pain"], meaning_forbidden=["have pain"]),
              Path("a.wav")),
             (item("b.wav", "b", split="holdout"), Path("b.wav"))]
    result = evaluate(cases, lambda path, language: "I have pain", {})
    assert result["splits"]["development"]["meaning_reversals"] == 1
    assert result["splits"]["holdout"]["cases"] == 1


def test_manifest_rejects_cross_split_hashes_and_duplicate_ids(tmp_path):
    first = wav(tmp_path / "a.wav", b"\0\0")
    second = wav(tmp_path / "b.wav", b"\0\0")
    manifest = {"cases": [item(first, "a"), item(second, "b", "holdout")]}
    with pytest.raises(ValueError):
        validate_manifest(manifest, tmp_path / "manifest.json")
    manifest["cases"][1]["case_id"] = "a"
    with pytest.raises(ValueError):
        validate_manifest(manifest, tmp_path / "manifest.json")


def test_manifest_empty_reference_and_forbidden_voice(tmp_path):
    quiet = wav(tmp_path / "quiet.wav", b"\0\0")
    case = item(quiet)
    case["reference"] = ""
    assert validate_manifest({"cases": [case]}, tmp_path / "manifest.json")
    case["wav_path"] = wav(tmp_path / "data" / "voice" / "a.wav", b"\0\0")
    with pytest.raises(ValueError):
        validate_manifest({"cases": [case]}, tmp_path / "manifest.json")


@pytest.mark.parametrize("manifest", [{}, {"cases": []}, {"cases": [{}]}, {"cases": "wrong"}])
def test_invalid_manifest(manifest, tmp_path):
    with pytest.raises(ValueError):
        validate_manifest(manifest, tmp_path / "manifest.json")



@pytest.mark.parametrize("reference,hypothesis,required,forbidden", [
    ("I have pain", "I have no pain", ["have pain"], ["no pain"]),
    ("I can cope", "I cannot cope", ["can cope"], ["cannot cope"]),
    ("I am not worried", "I am worried", ["not worried"], ["am worried"]),
    ("I have pain today", "I had pain yesterday", ["have pain today"], ["had pain yesterday"]),
    ("I have pain", "my sister has pain", ["I have pain"], ["sister has pain"]),
])
def test_minimal_pair_reversals(reference, hypothesis, required, forbidden):
    assert not meaning_preserved(hypothesis, required, forbidden)
    assert meaning_preserved(reference, required, forbidden)


@pytest.mark.parametrize("reference,hypothesis", [
    ("I can not cope", "I cannot cope"),
    ("I cannot cope", "I can't cope"),
])
def test_cannot_spelling_equivalence(reference, hypothesis):
    assert word_error(reference, hypothesis)["wer"] == 0
    assert meaning_preserved(hypothesis, ["cannot cope"], ["can cope"])


def test_critical_misses_distinguish_recognition_abstention_and_failure():
    cases = [(item(f"{i}.wav", str(i), critical_terms=["pain"]), Path(f"{i}.wav")) for i in range(3)]
    responses = iter(["I have a pen", None, TimeoutError("private detail")])
    def recognize(path, language):
        value = next(responses)
        if isinstance(value, Exception):
            raise value
        return value
    aggregate = evaluate(cases, recognize, {})["splits"]["development"]
    assert aggregate["critical_references"] == 3
    assert aggregate["critical_missed"] == 3
    assert aggregate["critical_missed_recognized"] == 1
    assert aggregate["critical_missed_abstained"] == 1
    assert aggregate["critical_missed_failed"] == 1
    assert [case["critical_missed"] for case in aggregate["case_results"]] == [1, 1, 1]
    assert "private detail" not in json.dumps(aggregate)
