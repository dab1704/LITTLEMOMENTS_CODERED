"""Command line for backend/voice/v2. Nothing here writes to a database.

Examples (run from the repo root):

  # analyse one clip against a stored baseline
  python -m backend.voice.v2.cli /path/to/clip.wav --baseline-json baseline.json

  # analyse against the scripted SYNTHETIC day-40 mother
  python -m backend.voice.v2.cli /path/to/clip.wav --demo-fixture

  # also run the monitor decision
  python -m backend.voice.v2.cli /path/to/clip.wav --demo-fixture \\
      --days-postpartum 40

The WAV is read, measured and printed as JSON, then forgotten. The file is
yours: keep it OUTSIDE the repo (decision D15 - no audio in git).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .analyse import analyse_clip
from .monitor import should_voice_monitor


def _load_clip_list(path):
    """A JSON file that is either a list of clip dicts or {"clips": [...]}."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        raw = raw.get("clips", [])
    if not isinstance(raw, list):
        raise ValueError(f"{path} must contain a list of clip dicts")
    return raw


def _baseline_from_args(args):
    if args.demo_fixture:
        from .fixtures import demo_baseline

        return demo_baseline(), "demo_day40 (synthetic)"
    if args.baseline_json:
        return _load_clip_list(args.baseline_json), str(args.baseline_json)
    return [], "none"


def build_parser():
    parser = argparse.ArgumentParser(
        prog="python -m backend.voice.v2.cli",
        description="Measure one 16 kHz mono WAV clip (voice channel v2).",
    )
    parser.add_argument("clip", help="path to the WAV. Keep it outside the repo.")
    parser.add_argument(
        "--baseline-json",
        help="JSON file with a list of stored clip dicts to use as her baseline",
    )
    parser.add_argument(
        "--demo-fixture",
        action="store_true",
        help="use the scripted SYNTHETIC day-40 mother as the baseline",
    )
    parser.add_argument(
        "--clips-json",
        help="JSON file with the clip list for should_voice_monitor "
        "(defaults to the baseline list)",
    )
    parser.add_argument(
        "--days-postpartum",
        type=int,
        default=None,
        help="also run should_voice_monitor with this days_postpartum",
    )
    parser.add_argument(
        "--compact", action="store_true", help="print JSON on one line"
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    try:
        baseline, baseline_name = _baseline_from_args(args)
        clips = _load_clip_list(args.clips_json) if args.clips_json else baseline

        started = time.perf_counter()
        clip_result = analyse_clip(args.clip, baseline)
        elapsed_s = time.perf_counter() - started

        monitor_result = None
        if args.days_postpartum is not None:
            monitor_result = should_voice_monitor(clips, args.days_postpartum)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    payload = {
        "clip": clip_result,
        "monitor": monitor_result,
        "baseline": {"source": baseline_name, "clips": len(baseline)},
        "elapsed_s": round(elapsed_s, 4),
        "engine": clip_result["engine"],
    }
    if args.compact:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
