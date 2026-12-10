"""Gate table over a folder of clips - the evidence for the PR (check V3).

    python -m backend.voice.v2.gate_table /path/to/clips

Prints one markdown row per WAV: the three gate measurements and PASS or the
abstain reason. The folder must be OUTSIDE the repo: no audio in git (D15).

Fresh clips are what this is for. The old volunteer clips are all under 7 s,
so they abstain on duration by design (decision D14).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .audio import as_mono, load_sound, measure_gates

HEADER = (
    "| clip | duration_s | level_range_db | speech_s | speech_frac | gate |\n"
    "|---|---:|---:|---:|---:|---|"
)


def row_for(path):
    """(name, duration_s, level_range_db, speech_s, speech_frac, gate) for one file."""
    name = Path(path).name
    try:
        sound = as_mono(load_sound(path))
        gates = measure_gates(sound)
    except Exception as exc:  # unreadable file is a failed gate, not a crash
        return (name, 0.0, 0.0, 0.0, 0.0, f"ABSTAIN: unreadable_audio ({exc})")

    gate = "PASS" if gates["ok"] else f"ABSTAIN: {gates['reason']}"
    return (
        name,
        round(gates["duration_s"], 2),
        round(gates["level_range_db"], 2),
        round(gates["speech_seconds"], 2),
        round(gates["speech_fraction"], 2),
        gate,
    )


def build_table(paths):
    rows = [row_for(p) for p in paths]
    lines = [HEADER]
    for name, dur, level, speech, frac, gate in rows:
        lines.append(
            f"| {name} | {dur} | {level} | {speech} | {frac} | {gate} |"
        )
    passed = sum(1 for r in rows if r[5] == "PASS")
    lines.append("")
    lines.append(f"**{passed} of {len(rows)} clips passed every gate.**")
    return "\n".join(lines), passed, len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m backend.voice.v2.gate_table",
        description="Markdown gate table for a folder of WAV clips "
        "(keep the folder outside the repo).",
    )
    parser.add_argument("folder", help="folder holding the WAV clips")
    parser.add_argument("--glob", default="*.wav", help="file pattern (default *.wav)")
    args = parser.parse_args(argv)

    folder = Path(args.folder)
    if not folder.is_dir():
        print(f"error: {folder} is not a folder", file=sys.stderr)
        return 1
    paths = sorted(p for p in folder.glob(args.glob) if p.is_file())
    if not paths:
        print(f"error: no files match {args.glob} in {folder}", file=sys.stderr)
        return 1

    table, _passed, total = build_table(paths)
    print(table)
    print(f"\n{total} clip(s) from {folder} - synthetic or recorded, never committed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
