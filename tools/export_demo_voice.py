"""Save DEMO-REAL's stored voice NUMBERS to backend/data/demo_real_voice.json, so a new database can be seeded with them.

Numbers only: no audio, no file path, no transcript, no name. days_ago 0 is her latest clip ("today").
Reads from a running demo backend (API_URL, default this computer) with the public demo staff login,
because her voice numbers are shown to staff only.

Run from the repo root, after tools/post_demo_clips.py:
    python tools/export_demo_voice.py
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

import httpx

BASE = os.environ.get("API_URL", "http://localhost:8000")
OUT = Path(__file__).resolve().parents[1] / "backend" / "data" / "demo_real_voice.json"
MOTHER = "DEMO-REAL"
DAYS = 40
STAFF = ("Demo Nurse", "263840")          # the public demo login from seed_demo.py (fake)
FEATURES = ("pitch_spread_st", "pause_share", "speech_rate", "energy_db")


def entries_from(clips):
    """The API's clips as the rows of the file. Only the keys listed here can ever be written."""
    days = [date.fromisoformat(clip["recorded_at"][:10]) for clip in clips]
    newest = max(days)
    return [{"days_ago": (newest - day).days,
             **{name: clip["features"][name] for name in FEATURES},
             "p_voice_concern": clip["p_voice_concern"]}       # None for her first 5 clips (no baseline yet)
            for day, clip in zip(days, clips)]


def main():
    with httpx.Client(base_url=BASE, timeout=30) as http:
        login = http.post("/staff/login", json={"name": STAFF[0], "pin": STAFF[1]})
        if login.status_code != 200:
            sys.exit(f"The demo staff login said {login.status_code}. Is this a demo backend with the demo data?")
        reply = http.get(f"/staff/mothers/{MOTHER}/voice-trend?source=talk",
                         headers={"Authorization": f"Bearer {login.json()['token']}"})
        if reply.status_code != 200:
            sys.exit(f"The voice trend for {MOTHER} said {reply.status_code}: {reply.text}")

    clips = reply.json()["clips"]
    if len(clips) != DAYS or not all(clip["usable"] for clip in clips):
        sys.exit(f"Expected {DAYS} usable clips, found {len(clips)} ({sum(c['usable'] for c in clips)} usable). "
                 "Nothing written.")
    entries = entries_from(clips)
    if [entry["days_ago"] for entry in entries] != list(range(DAYS - 1, -1, -1)):
        sys.exit("The clips are not one per day for 40 days in a row. Nothing written.")

    OUT.write_text(json.dumps(entries, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {len(entries)} entries to {OUT}")


if __name__ == "__main__":
    main()
