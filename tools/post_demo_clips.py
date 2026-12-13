"""Send the 40 demo clips to the running backend for the demo mother DEMO-REAL, one clip per day.

DEMO ONLY: it refuses to run unless MINDMOM_DEMO=1. The server is read from API_URL (default this computer).
The clips come from a real volunteer's recording: do NOT send them to a public server. Each clip goes through the real POST /voice, so the real monitor decides whether to fire.
The audio files are never committed.

Needs the backend to accept a demo-only "recorded_at" form field (it checks and tells you if not).
Run from the repo root, with the backend running in demo mode and DEMO-REAL seeded:
    python tools/post_demo_clips.py
"""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

BASE = os.environ.get("API_URL", "http://localhost:8000")      # the server to send to
CLIPS = Path(r"C:\Users\Debangshu Banerjee\Desktop\demo_voice\clips")
MOTHER = "DEMO-REAL"
DAYS = 40
STAFF = ("Demo Nurse", "263840")          # the public demo login from seed_demo.py (fake)
FEATURES = ("pitch_spread_st", "pause_share", "speech_rate", "energy_db")


def recorded_at(day):
    """Day 40 is now (a few minutes ago); day N is 40 - N days earlier, at 10:00 UTC. Naive UTC, as the database holds it."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if day >= DAYS:
        return now - timedelta(minutes=5)
    return datetime.combine(now.date() - timedelta(days=DAYS - day), datetime.min.time()) + timedelta(hours=10)


def main():
    if os.environ.get("MINDMOM_DEMO") != "1":
        sys.exit("Refusing to run: set MINDMOM_DEMO=1 (demo data only).")
    files = [CLIPS / f"day{d:02d}.wav" for d in range(1, DAYS + 1)]
    missing = [f.name for f in files if not f.exists()]
    if missing:
        sys.exit(f"Missing clips ({len(missing)}): run tools/make_demo_clips.py first.")

    with httpx.Client(base_url=BASE, timeout=120) as http:
        # does this backend accept a demo-only recorded date on /voice?
        schema = http.get("/openapi.json").json()
        text = str(schema.get("components", {}).get("schemas", {}))
        if "recorded_at" not in text:
            sys.exit("The backend's POST /voice does not accept 'recorded_at' yet, so every clip would be dated today.\n"
                     "Nothing was sent. Add the small demo-only change first (see the proposal), then run this again.")
        # log in as the demo mother through the demo login (the server only offers it in demo mode)
        login = http.post("/demo/login", json={"id": MOTHER})
        if login.status_code != 200:
            sys.exit(f"The demo login for {MOTHER} said {login.status_code}: {login.text}\n"
                     "Nothing was sent. Start the backend with MINDMOM_DEMO=1 and seed the demo data first.")
        mother_auth = {"Authorization": f"Bearer {login.json()['token']}"}
        staff = http.post("/staff/login", json={"name": STAFF[0], "pin": STAFF[1]}).json()
        have = http.get(f"/staff/mothers/{MOTHER}/voice-trend?source=talk",
                        headers={"Authorization": f"Bearer {staff['token']}"}).json()
        if have["clips"]:
            sys.exit(f"{MOTHER} already has {len(have['clips'])} voice clips (seeded from backend/data/demo_real_voice.json?).\n"
                     "Nothing was sent, or she would have every day twice.")
        for day, path in enumerate(files, start=1):
            with open(path, "rb") as audio:
                reply = http.post("/voice", data={"mother_id": MOTHER, "source": "talk",
                                                  "recorded_at": recorded_at(day).isoformat()},
                                  headers=mother_auth,
                                  files={"audio": (path.name, audio, "audio/wav")})
            if reply.status_code != 200:
                sys.exit(f"Day {day}: the backend said {reply.status_code}: {reply.text}")
            body = reply.json()
            print(f"day {day:2d}: usable={body['usable']} early_check_in={body['checkin_early']}")

        # read it back the way staff see it
        login = http.post("/staff/login", json={"name": STAFF[0], "pin": STAFF[1]}).json()
        trend = http.get(f"/staff/mothers/{MOTHER}/voice-trend?source=talk",
                         headers={"Authorization": f"Bearer {login['token']}"}).json()

    usable = [c for c in trend["clips"] if c["usable"]]
    first, last = usable[0], usable[-1]
    print(f"\nDay {first['days_postpartum']} vs Day {last['days_postpartum']} (synthetic demo data)")
    for name in FEATURES:
        print(f"  {name:16} {first['features'][name]:8.3f}  ->  {last['features'][name]:8.3f}")
    if first["days_postpartum"] != 1 or last["days_postpartum"] != DAYS:
        print("\nWARNING: the clips were NOT dated day 1 to day 40. The backend was probably not started with MINDMOM_DEMO=1,"
              "\nso it ignored recorded_at. Delete that demo database, start the backend with MINDMOM_DEMO=1 and try again.")
    decision = trend["voice_decision"]
    print(f"\nMonitor fires: {decision['fire']} ({decision['reason']}, {decision['low_clip_count']} low clips in the last 7 days)")


if __name__ == "__main__":
    main()
