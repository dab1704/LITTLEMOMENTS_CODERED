"""Offline ASR evaluation. Outputs never include audio paths or transcript text."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Expand common contractions without erasing negation.
CONTRACTIONS = {"can't": "cannot", "can't": "cannot", "cannot": "cannot",
                "won't": "will not", "isn't": "is not", "aren't": "are not",
                "didn't": "did not", "don't": "do not", "haven't": "have not",
                "hasn't": "has not", "wasn't": "was not", "couldn't": "could not"}


def tokens(text):
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    text = text.casefold().replace("’", "'")
    for old, new in CONTRACTIONS.items():
        text = re.sub(r"(?<!\w)" + re.escape(old) + r"(?!\w)", new, text)
    text = re.sub(r"\bcan\s+not\b", "cannot", text)
    return re.findall(r"[a-z0-9]+", text)


def edit_distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        next_row = [i]
        for j, y in enumerate(b, 1):
            next_row.append(min(next_row[-1] + 1, row[j] + 1, row[j - 1] + (x != y)))
        row = next_row
    return row[-1]


def word_error(reference, hypothesis):
    ref, hyp = tokens(reference), tokens(hypothesis)
    edits = edit_distance(ref, hyp)
    return {"edits": edits, "reference_words": len(ref),
            "wer": edits / len(ref) if ref else None,
            "empty_reference_insertions": len(hyp) if not ref else 0}


def contains_phrase(text, phrase):
    haystack, needle = tokens(text), tokens(phrase)
    return bool(needle) and any(haystack[i:i + len(needle)] == needle
                                for i in range(len(haystack) - len(needle) + 1))


def critical_terms(reference, hypothesis, terms):
    present = [p for p in terms if contains_phrase(reference, p)]
    absent = [p for p in terms if not contains_phrase(reference, p)]
    return {"reference_count": len(present),
            "recognized_count": sum(contains_phrase(hypothesis, p) for p in present),
            "false_insertions": sum(contains_phrase(hypothesis, p) for p in absent)}


def meaning_preserved(hypothesis, expected, forbidden):
    """Explicit case-specific required and contrast phrases, not clinical inference."""
    return (all(contains_phrase(hypothesis, p) for p in expected)
            and not any(contains_phrase(hypothesis, p) for p in forbidden))


def reversal(hypothesis, forbidden):
    return any(contains_phrase(hypothesis, p) for p in forbidden)


def validate_manifest(manifest, manifest_path):
    if not isinstance(manifest, dict) or not isinstance(manifest.get("cases"), list):
        raise ValueError("invalid manifest")
    seen_ids, seen_hashes = set(), {}
    cases = []
    forbidden = (ROOT / "data" / "voice").resolve()
    for case in manifest["cases"]:
        if not isinstance(case, dict):
            raise ValueError("invalid case")
        required = ("case_id", "source", "speaker_id", "condition", "wav_path", "reference", "split")
        if any(not isinstance(case.get(k), str) or (k != "reference" and not case[k].strip()) for k in required):
            raise ValueError("invalid case fields")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", case["case_id"]):
            raise ValueError("invalid case ID")
        if case["source"] not in ("synthetic", "consented") or case["split"] not in ("development", "holdout"):
            raise ValueError("invalid source or split")
        if case["case_id"] in seen_ids:
            raise ValueError("duplicate case ID")
        seen_ids.add(case["case_id"])
        path = Path(case["wav_path"])
        if not path.is_absolute():
            path = Path(manifest_path).resolve().parent / path
        try:
            path = path.resolve(strict=True)
            if path == forbidden or forbidden in path.parents or any(a.lower() == "data" and b.lower() == "voice" for a, b in zip(path.parts, path.parts[1:])) or not path.is_file() or path.suffix.lower() != ".wav":
                raise ValueError("invalid audio")
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
        except (OSError, RuntimeError):
            raise ValueError("invalid audio") from None
        if digest in seen_hashes and seen_hashes[digest] != case["split"]:
            raise ValueError("audio duplicated across splits")
        seen_hashes[digest] = case["split"]
        for key in ("critical_terms", "meaning_required", "meaning_forbidden"):
            if key in case and (not isinstance(case[key], list) or
                                any(not isinstance(x, str) or not tokens(x) for x in case[key])):
                raise ValueError("invalid annotations")
        cases.append((case, path))
    if not cases:
        raise ValueError("empty manifest")
    return cases


def evaluate(cases, recognizer, metadata):
    reports = {}
    for case, path in cases:
        split = case["split"]
        report = reports.setdefault(split, {"cases": 0, "abstentions": 0, "failures": 0,
            "reference_words": 0, "word_edits": 0, "empty_reference_insertions": 0,
            "critical_references": 0, "critical_recognized": 0, "critical_false_insertions": 0,
            "critical_missed": 0, "critical_missed_recognized": 0,
            "critical_missed_abstained": 0, "critical_missed_failed": 0,
            "meaning_cases": 0, "meaning_preserved": 0, "meaning_reversals": 0, "case_results": []})
        report["cases"] += 1
        try:
            prediction = recognizer(str(path), language="en")
            if prediction is None or (isinstance(prediction, str) and not prediction.strip()):
                status, prediction = "abstained", ""
                report["abstentions"] += 1
            elif not isinstance(prediction, str):
                status, prediction = "failed", ""
                report["failures"] += 1
            else:
                status = "recognized"
        except Exception:
            status, prediction = "failed", ""
            report["failures"] += 1
        wer = word_error(case["reference"], prediction)
        report["reference_words"] += wer["reference_words"]
        report["word_edits"] += wer["edits"]
        report["empty_reference_insertions"] += wer["empty_reference_insertions"]
        critical = critical_terms(case["reference"], prediction, case.get("critical_terms", []))
        report["critical_references"] += critical["reference_count"]
        report["critical_recognized"] += critical["recognized_count"]
        report["critical_false_insertions"] += critical["false_insertions"]
        missed = critical["reference_count"] - critical["recognized_count"]
        report["critical_missed"] += missed
        report["critical_missed_" + status] += missed
        required, forbidden = case.get("meaning_required", []), case.get("meaning_forbidden", [])
        meaning_ok = None
        is_reversal = False
        if required or forbidden:
            report["meaning_cases"] += 1
            meaning_ok = status == "recognized" and meaning_preserved(prediction, required, forbidden)
            is_reversal = status == "recognized" and reversal(prediction, forbidden)
            report["meaning_preserved"] += int(meaning_ok)
            report["meaning_reversals"] += int(is_reversal)
        report["case_results"].append({"case_id": case["case_id"], "status": status,
                                       "word_edits": wer["edits"], "critical_missed": missed, "meaning_preserved": meaning_ok,
                                       "meaning_reversal": is_reversal})
    for report in reports.values():
        report["wer"] = (report["word_edits"] / report["reference_words"]
                         if report["reference_words"] else None)
        report["critical_recall"] = (report["critical_recognized"] / report["critical_references"]
                                     if report["critical_references"] else None)
    return {"metadata": metadata, "splits": reports}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="local JSON manifest; never commit it")
    parser.add_argument("--model", required=True, help="model identifier/version, not a path")
    parser.add_argument("--runtime", required=True, help="runtime/version")
    parser.add_argument("--decode", required=True, help="decode settings (no sensitive data)")
    args = parser.parse_args(argv)
    # Metadata is deliberately restricted: it is included in the public report.
    if any(not re.fullmatch(r"[A-Za-z0-9_.:,+ =-]{1,120}", v) for v in (args.model, args.runtime, args.decode)):
        parser.error("metadata must be short, non-sensitive identifiers")
    try:
        with open(args.manifest, encoding="utf-8") as stream:
            cases = validate_manifest(json.load(stream), args.manifest)
        from backend.asr.transcribe import transcribe
        result = evaluate(cases, transcribe, {"model": args.model, "runtime": args.runtime,
                                               "decode": args.decode, "language": "en"})
    except (OSError, ValueError, json.JSONDecodeError):
        print("Evaluation failed: invalid manifest or unavailable local audio.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
