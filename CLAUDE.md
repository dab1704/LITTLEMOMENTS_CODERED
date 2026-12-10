# MindMom: rules for every Claude Code session on this team

## Read first
1. `docs/CONTEXT_AND_DECISIONS.txt`
2. `docs/ARCHITECTURE_FINAL.txt`

`docs/SPEC.md` is background only.

## Stack
- Backend: Python, FastAPI, SQLite/SQLAlchemy, in `backend/`.
- Frontend: React Native + Expo in JavaScript (not TypeScript, not a website), in `frontend/`.

## Safety
- The keyword safety gate runs BEFORE any AI.
- AI or voice can only raise a level, never lower it.
- Voice alone can only create a quiet MONITOR alert, never REFER or EMERGENCY.
- Tiers are ROUTINE / MONITOR / REFER / EMERGENCY.

## Who owns what
- Shreyas: `backend/voice/v2/` and `tests/test_voice_v2.py`.
- Mayank: `frontend/`.
- Debangshu: everything else.
- Work on your own branch (`shreyas/ml`, `mayank/ui`) and open a PR. Never push to main (Debangshu merges).

## Never put in git
- Voice or audio files, `.env` files, API keys or `.db` files.
- `tests/blind_*` files.

Tests use synthetic signals.

## Demo data
Fake only, and labelled DEMO / SYNTHETIC.

## Claims
- Say: "screening support", "tracking score, not a validated score", "voice change from her own baseline, a pilot signal".
- Never say: "detects depression", "diagnoses", "validated Kannada EPDS".
- Never quote safety numbers without their caveat: phrases we wrote ourselves are not accuracy, and dev-set numbers are not blind.

## Working style
- The owner is a beginner: keep code simple and commented.
- Explain changes in 3 lines max.
- Run pytest after every change and show the summary line.
