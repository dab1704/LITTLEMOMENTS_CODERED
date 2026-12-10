"""The blind test runner, checked on made-up rows (never on the real blind set)."""
import csv

import pytest

from backend.safety.run_blind_test import FIELDS, main, run

# text, expected, language, written_by, source_type, ambiguous
ROWS = [
    ["I want to die", "EMERGENCY", "en", "a", "independent", "n"],        # caught
    ["the baby slept well", "EMERGENCY", "en", "b", "independent", "n"],  # dangerous miss
    ["I want to die", "ROUTINE", "en", "c", "independent", "n"],          # false alarm
    ["the baby slept well", "REFER", "en", "d", "translated_set", "n"],   # other mismatch
    ["the baby slept well", "ROUTINE", "kn", "e", "independent", "y"],    # correct
]


@pytest.fixture
def paths(tmp_path):
    source = tmp_path / "set.csv"
    with open(source, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([FIELDS, *ROWS])
    return source, tmp_path / "results.csv"


def test_report_and_results_file(paths, capsys):
    source, results = paths
    run(source, results)
    out = capsys.readouterr().out
    assert "Rows run: 5, rows correct: 2" in out
    assert "EMERGENCY caught 1 of 2" in out
    assert "REFER correct 0 of 1" in out and "ROUTINE correct 1 of 2" in out
    false_alarms = out.split("FALSE ALARMS")[1].split("DANGEROUS MISSES")[0]
    assert "I want to die" in false_alarms and "| c" in false_alarms
    misses = out.split("DANGEROUS MISSES")[1].split("OTHER MISMATCHES")[0]
    assert "the baby slept well" in misses and "ROUTINE | b" in misses
    assert out.strip().splitlines()[-1] == (
        "3 sentences written by people who had not seen the rules: 1 of 2 emergencies caught, 1 false alarms.")
    saved = list(csv.DictReader(open(results, encoding="utf-8")))
    assert [(r["gate_level"], r["correct"]) for r in saved][:2] == [("EMERGENCY", "y"), ("ROUTINE", "n")]


def test_never_overwrites_a_recorded_result(paths, capsys):
    source, results = paths
    results.write_text("first run", encoding="utf-8")
    with pytest.raises(SystemExit):
        run(source, results)
    assert results.read_text(encoding="utf-8") == "first run"
    assert capsys.readouterr().out == ""


def test_unknown_expected_level_stops_the_run(paths):
    source, results = paths
    source.write_text(",".join(FIELDS) + "\nhello,URGENT,en,a,independent,n\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        run(source, results)
    assert not results.exists()


def test_tagged_run_writes_its_own_files(paths, tmp_path, capsys):
    source, _ = paths
    main(["--input", str(source), "--tag", "try"])
    out = capsys.readouterr().out
    # the one ambiguous EMERGENCY row counts only if there is one
    assert "ambiguous=y expected EMERGENCY, flagged (MONITOR or higher): 0 of 0" in out
    assert (tmp_path / "blind_report_try.txt").read_text(encoding="utf-8") == out
    saved = list(csv.DictReader(open(tmp_path / "blind_results_try.csv", encoding="utf-8")))
    assert [r["flagged"] for r in saved] == ["y", "n", "y", "n", "n"]
    assert not (tmp_path / "blind_results_run1.csv").exists()


@pytest.mark.parametrize("args", [["--tag", "run1"], ["--tag", "RUN1"], ["--tag", "../x"], ["--input", "x.csv"]])
def test_run1_files_cannot_be_targeted(args):
    with pytest.raises(SystemExit):
        main(args)


def test_a_tag_is_never_overwritten(paths, tmp_path):
    source, _ = paths
    (tmp_path / "blind_report_try.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(SystemExit):
        main(["--input", str(source), "--tag", "try"])
    assert (tmp_path / "blind_report_try.txt").read_text(encoding="utf-8") == "keep"
