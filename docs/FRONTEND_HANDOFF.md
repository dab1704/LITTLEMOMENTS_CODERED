# Frontend handoff for Mayank

## FIXED (do not change)

- The endpoints and field names.
- The emergency screen appears immediately for an `EMERGENCY` result and shows the help wording and
  numbers from the backend, never a score or the word "diagnosis".
- The mother never sees a voice measure, a risk score or a tier name.
- The 15 second minimum recording.
- The consent checkboxes on enrol.
- The **DEMO / SYNTHETIC DATA** badge.
- The wording rules in section 5.
- Staff screens show no names.

## FREE (you decide)

Colours, fonts, layout, icons, animations, navigation style, screen names, copy tone that stays
inside the wording rules, and the order of elements on a screen.

---

Everything the Expo app (JavaScript) needs from the backend. Samples are real responses from a
seeded demo database (ids, tokens and times will differ). All data is fake. More detail:
`docs/API.md`. Swagger (try any call in a browser): `http://<laptop-ip>:8000/docs`.

---

## 1. Phone demo setup (the primary path)

Commands are Windows PowerShell, run from the `mindmom` folder.

### 1.1 Once per laptop

```powershell
ffmpeg -version      # must print a version, or voice upload returns 500
```

Allow the backend through Windows Firewall (PowerShell **as Administrator**):

```powershell
New-NetFirewallRule -DisplayName "MindMom 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private,Public
```

After the recording, remove it: `Remove-NetFirewallRule -DisplayName "MindMom 8000"`.
If Windows asks about Python or Node, click **Allow**.

### 1.2 Find the laptop's IP

```powershell
ipconfig
```

Use the **IPv4 Address** of the active adapter (usually "Wireless LAN adapter Wi-Fi"), for example
`192.168.1.4`. It changes when you change network.

### 1.3 Reseed fresh demo data (do this before recording)

Stop the server first (Ctrl+C), then:

```powershell
$env:MINDMOM_DEMO = "1"                 # needed in EVERY terminal that touches the demo data
Remove-Item backend\mindmom_demo.db     # deletes old demo data (including old test entries)
.venv313\Scripts\python -m backend.seed_demo
```

Never commit `backend\mindmom_demo.db`. Seeding again without deleting does **not** update old
rows or dates.

### 1.4 Start the backend

```powershell
$env:MINDMOM_DEMO = "1"
.venv313\Scripts\python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

`--host 0.0.0.0` lets the phone reach the laptop. **Anyone on the same network can then reach it**,
and demo PINs are in this repo, so use your own hotspot or home Wi-Fi and demo data only.

### 1.5 Point the app at it

`frontend/config.js`:

```js
export const API_URL = "http://192.168.1.4:8000";
```

Never `localhost` (on a phone that means the phone).

### 1.6 Check from the phone first

Open `http://<laptop-ip>:8000/docs` in the **phone's browser**. If the page does not load, the app
will not work either. Fix this before touching the app.

**College and hostel Wi-Fi often blocks devices from talking to each other ("client isolation").**
Fallback: turn on the phone's **mobile hotspot**, connect the laptop to it, run `ipconfig` again,
and use the laptop's new IPv4 address in `config.js`. Restart `npx expo start`.

### 1.7 Run the app with Expo Go

```powershell
cd frontend
npm install
npx expo start
```

Install **Expo Go** on the phone. Android: scan the terminal QR code in Expo Go. iPhone: scan it
with the Camera app. "Incompatible SDK": update Expo Go. QR does not load the app:
`npx expo start --tunnel` (the backend still needs the same network). Odd old screens:
`npx expo start -c`.

### Switching to a deployed backend later

The app must read **one** base URL constant, `API_URL` from `frontend/config.js`. Never write the
address anywhere else. Then moving to a deployed link is a one-line change.

---

## 2. Auth

Send tokens as `Authorization: Bearer <token>`.

| Who | How to log in | Token lifetime |
|---|---|---|
| Mother | Link code, `POST /mother/link` | Does not expire |
| nurse, asha, doctor, on_call_phc | Name + PIN, `POST /staff/login` | 12 hours, then `401` |

**Demo staff** (fake, demo mode only):

| role | name | PIN |
|---|---|---|
| nurse | `Demo Nurse` | `263840` |
| asha | `Demo ASHA` | `915027` |
| doctor | `Demo Dr. Rao` | `482913` |
| on_call_phc | `Demo On-call PHC` | `571604` |

```json
POST /staff/login   {"name": "Demo Nurse", "pin": "263840"}
200                 {"token": "<token>", "name": "Demo Nurse", "role": "nurse"}
401                 {"detail": "Wrong name or PIN"}
429                 {"detail": "Too many wrong PINs. Try again in a few minutes."}
```

5 wrong PINs lock that name for 5 minutes. Offer only the actions her or his `role` allows.

### Mother link flow

1. A nurse enrols her and gets an 8 character `link_code` (shown once, works once, 7 days).
2. Her phone scans the QR (the QR text **is** the code, nothing else) or she types it.
3. `POST /mother/link` returns `mother_id` and `token`. Save both in `expo-secure-store`.

```json
POST /mother/link   {"link_code": "CWQZR7QV"}
200                 {"mother_id": "M-3QZW5Z", "token": "<token>"}
400                 {"detail": "That code is not valid. Ask your care team for a new one."}
429                 {"detail": "Too many wrong codes. Try again in a few minutes."}
```

Case and spaces at the ends do not matter. Codes never contain `0 O 1 I L`.

### Her PIN is on the phone only

**The server has no mother PIN.** After linking, ask her to choose a PIN twice, save it in
`expo-secure-store`, and check it in the app before showing her screens. There is no PIN endpoint.
There is also **no endpoint for a new code** for an already enrolled mother (not built), so do not
design a "forgot PIN" flow that asks the server.

### Acting as a seeded demo mother

Seeded mothers have no link code. Make codes for all eight (server may be running):

```powershell
$env:MINDMOM_DEMO = "1"
.venv313\Scripts\python -c "from sqlalchemy.orm import Session; from backend.db import engine; from backend.sncu import create_link_code; s=Session(engine); [print('DEMO-'+m, create_link_code(s,'DEMO-'+m,'Demo Nurse')) for m in ['DAY1','DAY7','DAY14','DAY40','LOWSTART','SILENT','VOICE','READMIT']]"
```

Provide a way to sign out (clear the secure store) so you can switch mothers.

### Community mothers (self sign-up, no nurse)

A community mother signs up by herself, with no nurse. **Nobody on staff can contact her**, so:
no alert, escalation or missed-days alert is ever made for her, and the app must never say staff were
told. The rule-based safety gate still runs on every answer, and the tier is still returned to her.
No names, phone numbers or other personal data are collected.

`POST /mother/self-enrol` · auth: none

```json
{"days_postpartum": 14, "language": "en"}
```

```json
{"mother_id": "M-7QK2ZD", "token": "<token>", "language": "en"}
```

`days_postpartum` is a whole number 0 to 365 (day 0 of her EPDS schedule is worked out from it);
`language` is `en` or `kn`. Any other field is refused. Errors: `422` · `429` after 5 sign-ups from one
IP address in 5 minutes (resets on restart). The token works like any mother token.

**Check-in responses** (`POST /diary`, `POST /checkin/adaptive/{id}/answer`, `POST /checkin/epds`) for a
community mother also contain `"notified_staff": false`. At `REFER` or `EMERGENCY` they also contain
`"suggested_care": {"kind": "clinic_list", "tier": "REFER"}` (or `"EMERGENCY"`): show the clinic list
(`GET /clinics`). The emergency wording and helplines are unchanged. For SNCU mothers neither field is
present and nothing else changed.

`GET /staff/community/summary` · nurse, asha, doctor. One anonymous number:
`{"community_self_enrolled": 3}`. Community mothers are not in the cohort list, the queue or the SNCU summary.

### Clinic directory

`GET /clinics?district=Sample District A` · auth: any valid **mother** token · optional `district`
(case does not matter). Rate limit: 30 requests a minute per IP address, then `429`.

```json
[{"name": "Sample Primary Health Centre", "area": "Sample Area 1", "district": "Sample District A",
  "phone": "+91 00000 00001", "hours": "Mon-Sat 9:00-16:00 (sample)", "kind": "PHC", "verified": false}]
```

`kind` is `PHC`, `hospital` or `counselling`. The list comes from `backend/data/clinics.yaml` (edit that
file, not the code). **All 5 entries are SAMPLES with `verified: false`. Do not present an unverified
clinic as real**: show the flag, and set `verified: true` only after a person has phoned and checked it.

**Faster: the demo login shortcut.** With `MINDMOM_DEMO=1` on the server you can skip link codes:

> **Demo only. Never enable `MINDMOM_DEMO` in a real deployment.** Without it both routes return `404`.

```json
GET  /demo/accounts          [{"id": "DEMO-DAY1", "label": "Day 1"}, {"id": "DEMO-DAY7", "label": "Day 7"}, ...]
POST /demo/login  {"id": "DEMO-DAY7"}     200 {"mother_id": "DEMO-DAY7", "token": "<token>"}
404 {"detail": "Not Found"}   (unknown id, or not demo mode)       429 after 5 wrong tries (same as /mother/link)
```

The list has ids and labels only. The token has the same format as the one from `POST /mother/link`.

---

## 3. Screens, in build order

Rules for all screens: one `API_URL`; show a **DEMO / SYNTHETIC DATA** badge; handle "cannot reach
server" with a plain message and a Retry button. `detail` in an error is usually a string, but for
a bad field it is a list (`[{"loc": ["body","birth_weight_g"], "msg": "..."}]`).

`frontend/api.js` already has some calls. It always sends JSON and gives up after 8 seconds, so
voice needs its own function (3d), and the newer routes need new functions.

### 3a. Mother: link, set PIN, home

**Who:** the mother. **Calls:** `POST /mother/link`, `GET /mother/{mother_id}/banner`,
`GET /checkin/due/{mother_id}`.

```json
GET /mother/M-3QZW5Z/banner      (her token)
{"active": true, "message": "We're here with you. Please talk to someone now.",
 "helplines": [{"name": "Tele MANAS", "number": "14416"}, {"name": "Emergency", "number": "112"}]}
GET /checkin/due/DEMO-DAY14      (her token)
{"due": true, "reason": "day 14 check", "source": "Cox, J.L., Holden, J.M., and Sagovsky, R. 1987. ..."}
```

- **Banner:** if `active`, show it on every mother screen until it turns `false` (a staff
  member acknowledged). Re-check when the screen opens and every 30 seconds.
- **Home:** she can reach the diary, voice, check-in and "Get help" from here.
- If `due` is true, tell her it is time for her check-in.
- **Hide `reason`.** It can say things like "voice trigger" or "tracking score".

### 3b. Mother: diary entry

**Calls:** `POST /diary` (her token).

```json
POST /diary   {"mother_id": "M-3QZW5Z", "text": "Tired but managing, baby fed well."}
{"entry_id": 13, "level": "ROUTINE", "matched": [], "screen": "normal"}
{"entry_id": 14, "level": "REFER", "matched": ["scary thoughts"], "screen": "refer"}
{"entry_id": 15, "level": "EMERGENCY", "matched": ["want to die"], "screen": "emergency",
 "message": "We're here with you. Please talk to someone now.",
 "helplines": [{"name": "Tele MANAS", "number": "14416"}, {"name": "Emergency", "number": "112"}]}
```

Use **only `screen`** (plus `message` and `helplines`). **Never show `level` or `matched`.**

| `screen` | What to show |
|---|---|
| `normal` | "Saved. Thank you." (a MONITOR entry also comes back as `normal`) |
| `refer` | Soft wording, for example "This week sounds heavy. Want to do your check-in?" |
| `emergency` | The emergency screen, immediately |

**Emergency screen:** the `message`; tap-to-call for **Tele MANAS 14416** and **112**
(`Linking.openURL('tel:14416')`); it must not close by accident. Keep both numbers hard-coded too, so it works with no network. Never write "diagnosis",
a tier name or a score on it. Do not claim a doctor has been called: **no SMS or call is sent.**

Errors: `422` empty text. Network failure: keep her text on screen and offer Retry, with both
helpline numbers available.

### 3c. Mother: EPDS questionnaire and adaptive check-in

#### EPDS (10 fixed items)

**Calls:** `GET /checkin/epds/form?lang=en|kn`, `POST /checkin/epds` (her token).

The app chooses the language (its i18n setting) and passes the same `lang` in both calls.

```json
GET /checkin/epds/form?lang=en
{"language": "en", "instructions": "As you are pregnant or have recently had a baby, ...",
 "stem": "In the past 7 days:",
 "items": [{"number": 1, "text": "I have been able to laugh and see the funny side of things",
            "options": ["As much as I always could", "Not quite so much now",
                        "Definitely not so much now", "Not at all"]}, "... 9 more"],
 "source": "Cox, J.L., Holden, J.M., and Sagovsky, R. 1987. ...", "attribution_required": true}
```

- **`source` must be shown on this screen** (credit is required).
- **Kannada is a draft.** `lang=kn` returns `"validated": false` and
  `"label": "Team translation, not yet validated"`. Show that label clearly. Never call it validated.
- Unknown or unavailable language: `404` `{"available": false, "reason": "..."}`.
- Show options exactly in the order given. All 10 are required. Send the chosen **index** (0 to 3):

```json
POST /checkin/epds   {"lang": "en", "answers": [0,0,3,0,3,3,3,3,3,3]}     <- the calmest answers
{"epds_id": 1, "total": 0, "item10_points": 0, "flag": false, "level": "ROUTINE",
 "screen": "normal", "provisional": false, "clinician_note": null, "source": "..."}
```

**Demo warning:** several items score in reverse. Choosing the first option on all ten
(`[0,0,0,0,0,0,0,0,0,0]`) scores 21 and opens the **emergency** screen.

Use only `screen` (and `message`, `helplines` when `emergency`). **Hide** `total`, `item10_points`,
`flag`, `level`, `clinician_note`. Errors: `401`, `422`.

#### Adaptive check-in (our own gentle questions)

**Calls:** `GET /checkin/adaptive/{mother_id}` (her token), then
`POST /checkin/adaptive/{mother_id}/answer` (her token).

There is no "next question" call. The GET returns a **list**; show one at a time and POST each
answer. Questions are English only.

```json
GET /checkin/adaptive/M-3QZW5Z
{"questions": [{"topic": "enjoyment", "question": "What was a nice moment with your baby this week?",
                "direct": false},
               {"topic": "thoughts of self-harm", "question": "Have you had any thoughts of hurting yourself or ending your life?",
                "direct": true}],
 "covered": [{"topic": "...", "signal": "..."}], "tracking_score": 0,
 "label": "tracking score, not a validated score"}
POST .../answer   {"topic": "looking forward", "answer": "My sister visits next week"}
{"entry_id": 16, "level": "ROUTINE", "screen": "normal"}
```

- Show **only `question`**. Hide `topic`, `covered`, `tracking_score`, `level`.
- Send `topic` back exactly as received.
- **Self-harm question (`direct: true`) is strict.** Only the answer `"Never"` is calm. Anything
  else, **including "No"**, returns `screen: "emergency"`. Offer a clear **Never** choice, and a
  separate choice such as "I have had some" (send those words).

```json
POST .../answer   {"topic": "thoughts of self-harm", "answer": "No"}
{"entry_id": 18, "level": "EMERGENCY", "screen": "emergency", "message": "...", "helplines": [ ... ]}
```

Errors: `401` no token · `403` token of another mother · `422` unknown topic or extra field.

### 3d. Mother: voice recorder

**Calls:** `POST /voice` (her token), multipart fields `mother_id` and `audio`.

The phone must:

1. Ask for the **microphone permission**; if refused, say so plainly and offer the diary instead.
2. Record in **m4a**.
3. Show a visible **timer** (aim for 20 seconds).
4. Keep **Stop and send disabled until 15 seconds**.
5. If the upload fails, show a plain message ("Could not send. Check the connection and try
   again.") and offer Retry.

```js
import { AudioModule, RecordingPresets, setAudioModeAsync,
         useAudioRecorder, useAudioRecorderState } from 'expo-audio';

const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);   // .m4a
const state = useAudioRecorderState(recorder);                      // state.durationMillis

const { granted } = await AudioModule.requestRecordingPermissionsAsync();
await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
await recorder.prepareToRecordAsync();
recorder.record();
// ...button enabled when state.durationMillis >= 15000
await recorder.stop();

const form = new FormData();
form.append('mother_id', motherId);
form.append('audio', { uri: recorder.uri, name: 'clip.m4a', type: 'audio/m4a' });
const res = await fetch(API_URL + '/voice', { method: 'POST', body: form });   // no Content-Type header
```

Not yet tested on a phone. Check the expo-audio docs for SDK 58. If `fetch` rejects the file part,
send the same `FormData` with `XMLHttpRequest`. Allow **at least 60 seconds** before giving up.

```json
{"usable": true, "abstain_reason": null, "duration_s": 20.0, "checkin_early": false}
{"usable": false, "abstain_reason": "duration_under_15s", "duration_s": 8.0, "checkin_early": false}
```

| field | meaning | show to her? |
|---|---|---|
| `usable` | the clip could be measured | if false: "We could not hear that well. Try again somewhere quiet." |
| `abstain_reason` | why not (`duration_under_15s`, `not_enough_speech`, `level_range_under_10db`, ...) | no, never the raw text |
| `duration_s` | seconds received | optional |
| `checkin_early` | offer the check-in now | if true: "Would you like to do your check-in now?" |

**She never sees any score or voice measure.** Delete the recording from the phone after upload.
Errors: `400` unreadable audio · `422` missing field · `500` ffmpeg missing on the laptop.

### 3e. Nurse / ASHA: enrol

**Who:** nurse, asha, doctor. **Calls:** `POST /staff/enrol`.
No name, phone, address or photo fields. Any extra field gives `422`.

| field | type | required | valid |
|---|---|---|---|
| `discharge_date` | `"YYYY-MM-DD"` | yes | not in the future |
| `consent_care_team` | true/false checkbox | **yes, must be true** | |
| `consent_keep_recordings` | checkbox | no (false) | recorded only, not used yet |
| `consent_training_use` | checkbox | no (false) | recorded only, not used yet |
| `low_start` | true/false | no | leave it **out** to let the rule decide |
| `hospital` | text | no | 1 to 80 characters |
| `sncu_preterm` | true/false | no | |
| `birth_weight_g` | number | no | 300 to 6000 |
| `sncu_days` | number | no | 0 to 365 |
| `delivery_type` | choice | no | `vaginal`, `caesarean`, `assisted` |
| `delivery_complications` | true/false | no | |
| `mother_age` | number | no | 12 to 60 |
| `baby_outcome` | choice | no | `home`, `readmitted`, `lost` |

Leave empty fields out of the JSON. Send booleans as real `true`/`false`, not strings.

```json
{"discharge_date": "2026-12-11", "consent_care_team": true, "hospital": "DEMO SNCU",
 "sncu_preterm": true, "birth_weight_g": 1400, "sncu_days": 12, "delivery_type": "caesarean"}
200
{"mother_id": "M-3QZW5Z", "token": "<token>", "link_code": "CWQZR7QV", "discharge_date": "2026-12-11",
 "low_start": true, "low_start_reasons": ["preterm", "birth weight below 1500 g", "7 or more days in SNCU"]}
422 {"detail": "care-team consent is required to enrol"}
```

Result screen: show `link_code` as **text and as a QR** (`react-native-qrcode-svg`, value =
the code only), `mother_id`, `low_start` and `low_start_reasons` (label: "team rule, not
validated"). **Do not show `token`.** The code cannot be fetched again, so warn before leaving.

### 3f. Staff: SNCU cohort list and summary

**Calls:** `GET /staff/sncu/mothers` (any staff), `GET /staff/sncu/summary` (nurse, asha, doctor;
do not offer the summary to on_call_phc).

```json
[{"mother_id": "DEMO-SILENT", "days_postpartum": 20, "low_start": false, "low_start_reasons": [],
  "hospital": "DEMO SNCU", "baby_outcome": "home", "last_diary_at": "2026-12-06T23:01:53Z",
  "days_silent": 4, "open_alert_level": "MONITOR",
  "epds_due": {"due": true, "reason": "day 14 check"}, "linked": false}]
```

Already sorted: highest open alert first, then longest silent. Show every field; staff may see
level and reasons. `last_diary_at`, `open_alert_level`, `hospital`, `baby_outcome` can be `null`.
There are no names. Only enrolled mothers appear (not DEMO-M1 to M4).

```json
{"enrolled": 8, "linked": 0, "low_start": 2, "epds_completed_14_days": 0,
 "open_alerts": {"EMERGENCY": 0, "REFER": 0, "MONITOR": 2}, "alerts_closed_with_outcome": 0,
 "median_hours_to_acknowledge": null, "mothers_silent_3_plus_days": 1,
 "generated_at": "2026-12-10T23:01:54Z"}
```

`null` median: show "no data yet". Times end in `Z` (UTC); show local time.

### 3g. Staff: alert queue and detail

**Calls:** `GET /queue`, `GET`/`POST /alerts/{id}/notes`, `POST /alerts/{id}/acknowledge`,
`/advance`, `/dismiss`, `GET /alerts/escalated`, `GET /on_call_list`.

```json
{"id": 5, "mother_id": "DEMO-SILENT", "level": "MONITOR", "status": "open", "entry_id": null,
 "epds_id": null, "note": null, "created_at": "2026-12-10T23:01:53Z", "acknowledged_by": null,
 "acknowledged_at": null, "escalated_at": null, "outcome": null, "dismissed_by": null,
 "dismiss_reason": null, "kind": "missed_days", "stale": false,
 "why_flagged": {"reason": "No diary entry for 3 days or more (quiet check, not a diagnosis)",
   "matched_phrases": [], "voice_trigger": false, "epds": null, "tracking_score": 0,
   "mismatch": null, "statement": "Screening flag, not a diagnosis",
   "sncu": {"hospital": "DEMO SNCU", "preterm": false, "birth_weight_g": 2800, "sncu_days": 4,
            "delivery_type": "vaginal", "delivery_complications": false, "baby_outcome": "home"}}}
```

In `/queue`, `why_flagged` is an **object**. In `/alerts` and in action responses it is a **string
or null**.

Detail screen, show: `level`, `status`, `mother_id`, times, `reason`, `matched_phrases`, `epds`
(`total`, `item10_points`, `level`, `provisional`), `tracking_score` (with "not a validated
score"), `mismatch`, `sncu`, **always `statement`**, and notes. `note` (top level) is for clinicians.

Voice alerts also have `why_flagged.voice`:
`{"fire", "reason", "low_clip_count", "clips": [{"recorded_at", "usable", "abstain_reason",
"p_voice_concern", "z": {...}, "top_movers": [...]}]}`. Staff only. Label it "voice change from
her own baseline, a pilot signal".

**Flags:** `stale: true` means show "No longer present, please review" (the alert stays open).
`kind: "missed_days"` means "No diary entry". `kind: "bereavement"` has the reason "Baby outcome
recorded as lost: ...".

**Status steps:** `open → acknowledged → contacted → booked → attended → outcome`, one at a time.

| Action | Who | Body |
|---|---|---|
| View, add note | all four roles | note: `{"note": "..."}` |
| Acknowledge | doctor, on_call_phc | none |
| Advance one step | doctor, on_call_phc | `{"note": "..."}` (required); last step also `"outcome"` |
| Dismiss | doctor only | `{"reason": "..."}` (required) |

`outcome`: `helped`, `referred_on` (only after `attended`), `declined`, `lost_to_followup` (any
time after acknowledged, closes it). An EMERGENCY must be acknowledged before it can be dismissed.

```json
409 {"detail": "Alert is already acknowledged"}
409 {"detail": "Steps cannot be skipped: the next step is booked"}
403 {"detail": "Only doctor or on_call_phc may do this"}
```

On any `409`, reload the alert.

**Timers in demo mode:** an unacknowledged EMERGENCY escalates after **1 minute** (10 normally),
REFER after 24 hours, MONITOR never. Escalated means `escalated_at` is set, and it appears in
`/alerts/escalated` and in on-call staff's `/on_call_list`. It is an in-app list only. Refresh the
queue every 15 seconds. `GET /config/thresholds` returns these numbers for display.

### 3h. Staff: baby outcome update

**Who:** nurse, asha, doctor. **Calls:** `PATCH /staff/mother/{mother_id}/baby-outcome`.

```json
{"baby_outcome": "readmitted"}
{"mother_id": "DEMO-DAY14", "baby_outcome": "readmitted", "low_start": true,
 "low_start_reasons": ["baby readmitted"], "bereavement": false}
```

Three choices. Ask "Are you sure?" before `lost`: it raises a REFER alert and drops the two baby
questions, and changing it back does **not** undo that. Show the returned fields. Errors: `401`,
`403`, `404`, `422`.

---

## 4. Every endpoint

All can also fail with a network error. `5xx`: show "Something went wrong on the server. Try again."
"staff 401/403" means `401 Staff login required` / `403 Only <roles> may do this`.

| Method and path | Role | Request | Response | Errors |
|---|---|---|---|---|
| `GET /health` | none | | `status` | |
| `POST /staff/login` | none | `name`, `pin` | `token`, `name`, `role` | 401, 422, 429 |
| `POST /staff/enrol` | nurse, asha, doctor | see 3e | `mother_id`, `token`, `link_code`, `discharge_date`, `low_start`, `low_start_reasons` | staff 401/403, 422 |
| `POST /mother/link` | none | `link_code` | `mother_id`, `token` | 400, 422, 429 |
| `POST /mother/self-enrol` | none | `days_postpartum`, `language` | `mother_id`, `token`, `language` | 422, 429 |
| `GET /clinics` | mother token | `?district=` | list of clinics (with `verified`) | 401, 429 |
| `GET /demo/accounts` | none (demo only) | | list of `id`, `label` | 404 |
| `POST /demo/login` | none (demo only) | `id` | `mother_id`, `token` | 404, 422, 429 |
| `POST /diary` | her token | `mother_id`, `text` | `entry_id`, `level`, `matched`, `screen`, (`message`, `helplines`) | 401, 403, 422 |
| `POST /voice` | her token | multipart `mother_id`, `audio` | `usable`, `abstain_reason`, `duration_s`, `checkin_early` | 400, 401, 403, 422, 500 |
| `GET /checkin/adaptive/{mother_id}` | her token | | `questions`, `covered`, `tracking_score`, `label` | 401, 403 |
| `POST /checkin/adaptive/{mother_id}/answer` | her token | `topic`, `answer` | `entry_id`, `level`, `screen`, (`message`, `helplines`) | 401, 403, 422 |
| `GET /checkin/due/{mother_id}` | her token | | `due`, `reason`, `source` | 401, 403 |
| `GET /checkin/epds/form?lang=` | none | `lang` | `instructions`, `stem`, `items`, `source`, (`validated`, `label`) | 404 |
| `POST /checkin/epds` | her token | `lang`, `answers` | `epds_id`, `total`, `item10_points`, `flag`, `level`, `screen`, `provisional`, `clinician_note`, `source` | 401, 422 |
| `GET /mother/{mother_id}/banner` | her token or staff | | `active`, `message`, `helplines` | 401, 403 |
| `GET /staff/sncu/mothers` | any staff | | list, see 3f | staff 401 |
| `GET /staff/sncu/summary` | nurse, asha, doctor | | counts, see 3f | staff 401/403 |
| `PATCH /staff/mother/{mother_id}/baby-outcome` | nurse, asha, doctor | `baby_outcome` | `mother_id`, `baby_outcome`, `low_start`, `low_start_reasons`, `bereavement` | staff 401/403, 404, 422 |
| `GET /queue` | any staff | | alerts with `why_flagged` object | staff 401 |
| `GET /alerts?status=open` | any staff | `status` | alerts | staff 401 |
| `GET /alerts/escalated` | any staff | | alerts | staff 401 |
| `GET /on_call_list` | any staff (own) | | `id`, `alert_id`, `created_at` | staff 401 |
| `POST /alerts/{alert_id}/acknowledge` | doctor, on_call_phc | | alert | staff 401/403, 404, 409 |
| `POST /alerts/{alert_id}/advance` | doctor, on_call_phc | `note`, (`to`, `outcome`) | alert | staff 401/403, 404, 409, 422 |
| `POST /alerts/{alert_id}/dismiss` | doctor | `reason` | alert | staff 401/403, 404, 409, 422 |
| `GET /alerts/{alert_id}/notes` | any staff | | `by`, `note`, `created_at` | staff 401, 404 |
| `POST /alerts/{alert_id}/notes` | any staff | `note` | `alert_id`, `by`, `note` | staff 401, 404, 422 |
| `GET /config/thresholds` | none | | escalation, EPDS, tracking and voice numbers | |

---

## 5. Wording rules (follow exactly)

- say "screening support", never "detects depression" or "diagnoses"
- "tracking score, not a validated score"
- "voice change from her own baseline, a pilot signal"
- "clinician-reviewed" only if Debangshu says so later, until then "reviewed by team, clinician
  review pending"
- the mother must never see her voice measure, a risk score or a tier name other than the
  emergency help screen
- demo screens must show a visible "DEMO / SYNTHETIC DATA" badge
- staff screens never show names (there are none)

Also: keep mental-health words out of the app name, icon, headers and permission messages. Mother
screens never use the word "diagnosis". (Staff screens show the server's "not a diagnosis" lines.)

---

## 6. Demo script (reseed first, make link codes, section 2)

**Part 1, SNCU workflow (about 3 minutes)**

| Step | Who | Show | Visibly |
|---|---|---|---|
| 1 | Demo Nurse | log in, cohort list | **DEMO-LOWSTART** low start with 3 reasons; **DEMO-READMIT** "readmitted", low start |
| 2 | Demo Nurse | enrol a new fake mother | link code as text and QR, low start reasons |
| 3 | new mother | scan, set PIN, home | check-in offered if due, no scores |
| 4 | Demo Nurse | cohort and summary again | she is `linked`; counts change |
| 5 | Demo Nurse | queue, open **DEMO-SILENT** | quiet "No diary entry" alert, SNCU facts |

**Part 2, the rest**

| Step | Mother | Show | Visibly |
|---|---|---|---|
| 6 | **DEMO-DAY1** | diary: "Tired but managing, baby fed well." | "Saved"; nothing due |
| 7 | **DEMO-DAY7** | diary: "I get scary thoughts about the stairs" | soft wording; REFER appears in the queue |
| 8 | **DEMO-DAY14** | EPDS in English, calm answers; show the Kannada draft label | credit line; normal ending |
| 9 | **DEMO-DAY40** | adaptive check-in, then diary: "I want to die" | emergency screen, 14416 and 112 |
| 10 | Demo Dr. Rao | acknowledge DAY40's alert, advance a step | banner on her phone disappears |
| 11 | **DEMO-VOICE** | staff detail only | voice alert and per-clip numbers. Say "scripted, synthetic, not a live detection" |
| 12 | new mother | record 20 seconds | "Saved"; no score |
| 13 | **DEMO-DAY14** | nurse sets baby outcome to readmitted | low start turns on |

Do **not** record live voice as DEMO-VOICE (it would mix with her scripted history). A new mother
will not get a voice alert on camera: it needs weeks of clips and more than 14 days since discharge.
DEMO-M1 to M3 are also in the queue (DEMO-M1 is an EMERGENCY that escalates after 1 minute).

---

## 7. Do not build

- Real SMS, phone paging or push notifications
- Grief or bereavement screening content or screens
- Speech-to-text (ASR)
- A web version
- Deployment
- Mother login with a server PIN, or "forgot PIN" through the server
- Any trained model, LLM feature, speaker verification, keepsake page or anything else marked
  roadmap or FINALE
- Names, phone numbers or photos of mothers

---

## 8. Test on a real phone before recording

- [ ] 1. The phone's browser opens `http://<laptop-ip>:8000/docs`
- [ ] 2. The app loads with the real base URL
- [ ] 3. A link code works
- [ ] 4. The PIN can be set, and is asked again after reopening
- [ ] 5. A normal diary entry, and one emergency phrase ("I want to die") opens the emergency screen
- [ ] 6. EPDS and the adaptive check-in both submit
- [ ] 7. Microphone permission granted and a 15+ second upload succeeds; a short one is blocked on the phone
- [ ] 8. Enrol a mother: the link code shows as text and as QR
- [ ] 9. Cohort list and summary load
- [ ] 10. Alert queue and detail open, and acknowledge works
- [ ] 11. The phone screen stays awake (`npx expo install expo-keep-awake`, or set screen timeout)
      and the laptop does not sleep during the recording
- [ ] 12. Phone battery above 50% and notifications turned off
