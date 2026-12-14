<h1 align="center">LittleMoments</h1>

<p align="center"><b>A quiet check-in for new mothers.</b><br><a href="https://huggingface.co/spaces/banerjeedebangshu05/littlemoments">Live demo(this is just the webapp for the judges to get a feel of our app the main portype is the mobile app) </a> · <a href="https://littlemoments-api.onrender.com/health">API status</a> · Code Red '26, Unisys Challenge 10</p>

Screening support for postpartum depression in mothers of babies discharged from Special Newborn Care Units (SNCUs) in India.

Team **C1CORE**, BMS Institute of Technology and Management. Built for Code Red '26, Unisys Challenge 10.

> LittleMoments is screening support, not a diagnosis. If you or someone you know feels unsafe, call **112** or **Tele MANAS 14416**..

## Screenshots

| Welcome | Private diary | Talk with Maya | Care queue (staff) | Voice trend (staff) |
|---|---|---|---|---|
| <img src="docs/screenshots/welcome.jpg" width="160"> | <img src="docs/screenshots/journal.jpg" width="160"> | <img src="docs/screenshots/talk.jpg" width="160"> | <img src="docs/screenshots/care-queue.jpg" width="160"> | <img src="docs/screenshots/voice-trend.jpg" width="160"> |

The voice trend screen shows synthetic demo data.

## Live links

| What | Link |
|---|---|
| Web app (demo) | https://huggingface.co/spaces/banerjeedebangshu05/littlemoments |
| Backend API | https://littlemoments-api.onrender.com (health check: `/health`) |
| Code | https://github.com/dab1704/LITTLEMOMENTS_CODERED |

The backend runs on a free server that sleeps when idle. **The first load can take up to a minute.** If the app says it cannot reach the server, wait a minute and try again.

The web app is a demo build. Some features differ from the mobile app: Maya uses the browser's voice, and the baby diary is available only in the mobile app.

## Try the demo

**As a mother:** on the welcome screen, press and hold the logo for about 1.5 seconds, then pick **Day 40 story**.

**As staff:** choose staff login and use a demo account.

| Demo account | PIN |
|---|---|
| Demo Nurse | 263840 |
| Demo Dr. Rao | 482913 |
| Demo On-call PHC | 571604 |
| Demo ASHA | 915027 |

All demo accounts and demo data are synthetic. The Day 40 voice trend is a controlled demonstration built from one consenting volunteer's recording. Only derived numbers are used, and no audio is published.

## What it does

**For mothers**
- A private diary
- **Talk:** speak to Maya, a guide, in her own words. Speech is turned into text on the server by **Shruti**, an offline speech-to-text model. Audio and transcripts are not stored.
- **EPDS:** a scheduled, standard postpartum depression questionnaire
- Helpline card (Tele MANAS 14416, 112) whenever something looks urgent

**For care teams**
- A follow-up queue sorted by urgency, with the reason for each flag
- Each mother's page shows recent topics and her voice trend against her own baseline

## Safety first

- A rule-based safety gate runs **before** any AI, with these levels: EMERGENCY > REFER > MONITOR > ROUTINE.
- AI, voice and speech-to-text can only **raise** a level, never lower it.
- A voice change alone raises at most a quiet MONITOR flag for a nurse.
- Mothers never see scores. A nurse always decides what to do.
- Mothers not linked to a care team are never told that a care team was alerted.

## Voice baseline (exploratory pilot signal)

The app compares each mother only with her own earlier recordings. It does not compare her with other people. It tracks:

- Pitch spread
- Pause share
- Speech rate
- Loudness

It needs at least 5 usable clips before it compares anything. This is an exploratory signal for follow-up, not a diagnostic tool.

## Tech stack

- **Mobile app:** React Native (Expo)
- **Backend:** Python 3.13, FastAPI, SQLAlchemy, SQLite
- **Speech-to-text:** Shruti by Udgam Labs (Apache-2.0), run offline with Cactus
- **Deployment:** backend on Render (Docker), web build on Hugging Face Spaces
- **Tests:** over 1,390 automated tests (pytest)

## Run locally

**Backend** (Windows PowerShell, Python 3.13):

```powershell
python -m venv .venv313
.\.venv313\Scripts\Activate.ps1
pip install -r requirements.txt
$env:MINDMOM_DEMO="1"
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

To turn on Talk speech-to-text:
1. Install `cactus-compute`.
2. Download the Shruti model.
3. Set `ASR_ENABLED=1` and `ASR_MODEL_PATH` to the model file.

See `docs/DEPLOY.md`.

**Mobile app:**

```powershell
cd frontend
npm install
$env:EXPO_PUBLIC_API_URL="http://<your-laptop-ip>:8000"
npx expo start -c
```

Scan the QR code with Expo Go. The phone and the laptop must be on the same Wi-Fi.

**Tests:**

```powershell
python -m pytest -q
```

## Team C1CORE

| Name | Role |
|---|---|
| Debangshu Banerjee | Team lead: backend, safety gate, Talk pipeline, deployment |
| Reyyi Shreyas | Voice analysis and ML |
| Mayank Prakash | Frontend, UX and design |
| Prakash Raj Gupta | Shruti evaluation and web app |
