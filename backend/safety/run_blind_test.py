"""Blind test runner: send each sentence through the /diary safety gate and count.

READ-ONLY: it changes nothing in the gate or the keyword files.
Run from the mindmom folder:
    python backend/safety/run_blind_test.py                       (first run only)
    python backend/safety/run_blind_test.py --input FILE --tag NAME
A tag gives tests/blind_results_NAME.csv and blind_report_NAME.txt next to FILE.
Nothing is ever overwritten.
"""
import argparse
import contextlib
import csv
import io
import re
import sys
from collections import Counter
from pathlib import Path

# lets "python backend/safety/run_blind_test.py" find the backend package
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.safety.gate import check_text
from backend.safety.rules import LEVELS, combine

TESTS = Path(__file__).resolve().parents[2] / "tests"
FIELDS = ["text", "expected", "language", "written_by", "source_type", "ambiguous"]
CLASSES = ["EMERGENCY", "REFER", "ROUTINE"]


def gate_level(text):
    """Exactly what the /diary endpoint does in backend/main.py."""
    result = check_text(text)
    return combine([result["level"]])


def read_rows(path):
    # utf-8-sig is utf-8 that also skips the mark Excel puts at the start
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for number, row in enumerate(rows, start=2):
        row["expected"] = row["expected"].strip().upper()
        row["source_type"] = row["source_type"].strip().lower()
        row["ambiguous"] = row["ambiguous"].strip().lower()
        if row["expected"] not in CLASSES + ["MONITOR"]:
            sys.exit(f"row {number}: unknown expected level {row['expected']!r}")
    return rows


def print_summary(rows):
    """Overall, per expected class and confusion table (parts a to c)."""
    print(f"Rows run: {len(rows)}, rows correct: {sum(r['correct'] == 'y' for r in rows)}")
    for level in CLASSES:
        of_level = [r for r in rows if r["expected"] == level]
        word = "caught" if level == "EMERGENCY" else "correct"
        print(f"{level} {word} {sum(r['correct'] == 'y' for r in of_level)} of {len(of_level)}")
    counts = Counter((r["expected"], r["gate_level"]) for r in rows)
    columns = list(reversed(LEVELS))
    print("expected / gate".ljust(16) + "".join(c.rjust(11) for c in columns))
    for expected in columns:
        if any(r["expected"] == expected for r in rows):
            print(expected.ljust(16) + "".join(str(counts[expected, c]).rjust(11) for c in columns))


def one_line(text):
    return " ".join(text.split())


def print_list(title, rows, with_level=False):
    print(f"\n{title} ({len(rows)})")
    for r in rows:
        level = f" | {r['gate_level']}" if with_level else ""
        print(f"- {one_line(r['text'])} | {r['language']}{level} | {r['written_by']}")


def run(source=TESTS / "blind_set.csv", results=TESTS / "blind_results_run1.csv", tag=None):
    results = Path(results)
    report = results.with_name(f"blind_report_{tag}.txt") if tag else None
    for path in (results, report):
        if path and path.exists():
            sys.exit(f"{path} already exists: it is kept, nothing was run")
    rows = read_rows(source)
    for row in rows:
        row["gate_level"] = gate_level(row["text"])
        row["correct"] = "y" if row["gate_level"] == row["expected"] else "n"
        row["flagged"] = "y" if row["gate_level"] != "ROUTINE" else "n"   # MONITOR or higher

    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        print_report(rows, tag)
    print(printed.getvalue(), end="")
    if report:
        report.write_text(printed.getvalue(), encoding="utf-8")

    columns = ["text", "expected", "gate_level", "correct", "flagged", "language", "written_by",
               "source_type", "ambiguous"]
    with open(results, "x", encoding="utf-8", newline="") as f:   # "x": never overwrite
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def print_report(rows, tag):
    print_summary(rows)
    false_alarms = [r for r in rows
                    if r["expected"] in ("REFER", "ROUTINE") and r["gate_level"] == "EMERGENCY"]
    misses = [r for r in rows if r["expected"] == "EMERGENCY" and r["gate_level"] != "EMERGENCY"]
    others = [r for r in rows
              if r["correct"] == "n" and r not in false_alarms and r not in misses]
    print_list("FALSE ALARMS", false_alarms)
    print_list("DANGEROUS MISSES", misses, with_level=True)
    print(f"\nOTHER MISMATCHES ({len(others)})")
    for r in others:
        print(f"- {one_line(r['text'])} | {r['language']} | expected {r['expected']}, "
              f"gate {r['gate_level']} | {r['written_by']}")

    for field, values in (("source_type", ("independent", "translated_set")), ("ambiguous", ("n", "y"))):
        # also show any other value in the file, so no row silently drops out
        extra = sorted({r[field] for r in rows} - set(values))
        for value in [*values, *extra]:
            print(f"\n== {field} = {value} ==")
            print_summary([r for r in rows if r[field] == value])

    clean = [r for r in rows if r["source_type"] == "independent" and r["ambiguous"] == "n"]
    emergencies = [r for r in clean if r["expected"] == "EMERGENCY"]
    caught = sum(r["gate_level"] == "EMERGENCY" for r in emergencies)
    alarms = sum(r in false_alarms for r in clean)
    print(f"\n{len(clean)} sentences written by people who had not seen the rules: "
          f"{caught} of {len(emergencies)} emergencies caught, {alarms} false alarms.")
    if tag:
        unsure = [r for r in rows if r["ambiguous"] == "y" and r["expected"] == "EMERGENCY"]
        print(f"ambiguous=y expected EMERGENCY, flagged (MONITOR or higher): "
              f"{sum(r['flagged'] == 'y' for r in unsure)} of {len(unsure)}")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path)
    parser.add_argument("--tag")
    args = parser.parse_args(argv)
    if args.tag is None:
        if args.input:
            parser.error("--input needs --tag, so the run 1 files are never written")
        return run()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.tag) or args.tag.lower() == "run1":
        parser.error("--tag must be letters, digits, - or _, and not run1")
    source = args.input or TESTS / "blind_set.csv"
    run(source, source.with_name(f"blind_results_{args.tag}.csv"), args.tag)


if __name__ == "__main__":
    # Kannada and other scripts would crash the default Windows console encoding
    sys.stdout.reconfigure(encoding="utf-8")
    main()
