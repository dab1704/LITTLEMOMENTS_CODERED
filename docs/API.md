# MindMom API (for the frontend team)

Base URL in development: `http://localhost:8000`. All bodies are JSON unless stated.

## Read this first

- **Staff endpoints, the banner and `POST /checkin/epds` check who is calling. All other mother endpoints are open.**
  Do not use real patient data yet.
- **`level`** is one of `ROUTINE`, `MONITOR`, `REFER`, `EMERGENCY` (lowest to highest).
- **When `screen` is `"emergency"`**, show `message` and `helplines` at once.
- **Never show `clinician_note`, `note`, scores or `matched` to the mother.**
- **When a response has `source`** next to EPDS wording or results, show it on the screen.
- **422** means the request is wrong. Its body is `{"detail": [{"type": "...", "loc": ["body", "answers"], "msg": "...", "input": "..."}]}`.

## Summary

| Endpoint | Auth | Status |
|---|---|---|
| `GET /health` | none | built |
| `POST /diary` | her own session | built |
| `POST /voice` | mother token | built |
| `GET /checkin/adaptive/{mother_id}` | her own session | built |
| `GET /checkin/due/{mother_id}` | her own session | built |
| `GET /checkin/epds/form` | none | built |
| `POST /checkin/epds` | mother session | built |
| `POST /staff/login` | none | built |
| `POST /staff/enrol` | nurse, asha, doctor | built |
| `POST /mother/link` | link code | built |
| `POST /mother/self-enrol` | none | built |
| `GET /clinics` | mother session | built |
| `GET /staff/community/summary` | nurse, asha, doctor | built |
| `GET /demo/accounts` | none, demo only | built |
| `POST /demo/login` | none, demo only | built |
| `GET /staff/sncu/mothers` | staff | built |
| `PATCH /staff/mother/{id}/baby-outcome` | nurse, asha, doctor | built |
| `GET /staff/sncu/summary` | nurse, asha, doctor | built |
| `GET /alerts` | staff | built |
| `GET /alerts/escalated` | staff | built |
| `GET /queue` | staff | built |
| `GET /on_call_list` | staff | built |
| `POST /alerts/{alert_id}/acknowledge` | doctor, on_call_phc | built |
| `POST /alerts/{alert_id}/advance` | doctor, on_call_phc | built |
| `POST /alerts/{alert_id}/dismiss` | doctor | built |
| `GET /alerts/{alert_id}/notes` | staff | built |
| `POST /alerts/{alert_id}/notes` | staff | built |
| `GET /mother/{mother_id}/banner` | her session, or staff | built |
| `GET /config/thresholds` | none | built |
| `POST /checkin/adaptive/{mother_id}/answer` | her own session | built |

## Mother session

Send `Authorization: Bearer <token>`. Enrolment (`POST /staff/enrol`, built) returns the token for her app.
For testing, run this and copy the printed token:

```
.venv313\Scripts\python -m backend.checkin.mother_session m1
```

Tokens do not expire yet.

**Every route a mother uses needs her token** (`401` without it). Where a route names a mother, in the
path or the body, it must be hers (`403` otherwise). Public: sign-up, linking, demo login, the EPDS form.

**Demo mode** (`MINDMOM_DEMO=1`): `python -m backend.seed_demo` prints a session token for each demo
mother. Outside demo mode, `POST /staff/enrol` (built) is how a mother gets a token.

---

## Health

`GET /health` · auth: none

Request: no body.

```json
{"status": "ok"}
```

Errors: none.

## Diary

`POST /diary` · auth: **her own mother session token**

```json
{"mother_id": "m1", "text": "I want to die"}
```

```json
{"entry_id": 2, "level": "EMERGENCY", "matched": ["want to die"], "screen": "emergency",
 "message": "We're here with you. Please talk to someone now.",
 "helplines": [{"name": "Tele MANAS", "number": "14416"}, {"name": "Emergency", "number": "112"}]}
```

`screen` is `normal`, `refer` or `emergency`. `message` and `helplines` appear only for `emergency`.

**MONITOR alerts (quiet).** A `MONITOR` entry puts an `open` MONITOR alert in the care-team queue.
The response is `screen: "normal"`: no emergency screen, banner or helplines, and MONITOR **never
escalates**. It moves through the same steps as other alerts.

If she already has an `open` MONITOR alert from the last 24 hours (from any source), no new alert is
made: the entry is added to that alert's notes (`by: "system"`, with the entry number and matched
phrases). `REFER` and `EMERGENCY` entries always create their own alert.

Errors: `422` missing or empty `mother_id` or `text` · `401` no or bad mother token · `403` another mother's token (`mother_id` must be hers).

## Voice

`POST /voice` · auth: **mother token** (`Authorization: Bearer <token>`) · `multipart/form-data`

| Field | Value |
|---|---|
| `mother_id` | `m1` |
| `audio` | the recording (wav, ogg, mp4 and other formats ffmpeg reads) |

```json
{"usable": true, "abstain_reason": null, "duration_s": 20.0, "checkin_early": false}
```

**No level and no score is returned.** `checkin_early: true` means: offer her the check-in early.
A clip under 15 seconds, or one that cannot be measured, has `usable: false` and an
`abstain_reason` (still status 200). Only numbers are stored; the audio is deleted after analysis.
Spoken words are **not** checked by the safety gate.

Voice change vs her own baseline is a pilot signal, not a diagnosis. It can only create a quiet
MONITOR alert, and never on day 14 or earlier after discharge.

Errors: `400` `{"detail": "could not read this audio file"}` · `422` missing field · `401` no or bad mother token · `403` the token belongs to another mother than
`mother_id` · `500` ffmpeg not installed on the server.

## Staff login

`POST /staff/login` · auth: none

```json
{"name": "Demo Dr. Rao", "pin": "000000"}
```

```json
{"token": "<token>", "name": "Demo Dr. Rao", "role": "doctor"}
```

Send `Authorization: Bearer <token>` on every staff endpoint. A token lasts 12 hours.

Errors: `401` `{"detail": "Wrong name or PIN"}` · `429` after 5 wrong PINs (locked for 5 minutes) · `422`.

| Action | nurse | asha | doctor | on_call_phc |
|---|---|---|---|---|
| View alerts, queue, notes; add notes | yes | yes | yes | yes |
| Acknowledge, advance (including the outcome) | no | no | yes | yes |
| Dismiss | no | no | yes | no |

All staff endpoints can also return `401` `{"detail": "Staff login required"}` and `403` (wrong role).

## Enrol a mother

`POST /staff/enrol` · auth: nurse, asha or doctor

```json
{"discharge_date": "2026-12-10", "low_start": false, "consent_care_team": true,
 "consent_keep_recordings": false, "consent_training_use": false,
 "hospital": "Demo SNCU (synthetic)", "sncu_preterm": true, "birth_weight_g": 1200, "sncu_days": 18,
 "delivery_type": "caesarean", "delivery_complications": true, "mother_age": 26, "baby_outcome": "home"}
```

`discharge_date` and `consent_care_team` are required; the consent flags default to `false`.

Optional SNCU discharge facts:

| Field | Allowed |
|---|---|
| `hospital` | text, 1 to 80 characters (a hospital name only, never a person's details) |
| `sncu_preterm`, `delivery_complications` | `true` / `false` |
| `birth_weight_g` | 300 to 6000 |
| `sncu_days` | 0 to 365 |
| `mother_age` | 12 to 60 |
| `delivery_type` | `vaginal`, `caesarean`, `assisted` |
| `baby_outcome` | `home`, `readmitted`, `lost` |

**Low-start rule** (team rule, not validated, needs clinician review): if `low_start` is sent, it
wins. If it is left out, `low_start` is `true` when ANY of these hold: `sncu_preterm` is true;
`birth_weight_g` below 1500; `sncu_days` 7 or more; `baby_outcome` is `readmitted` or `lost`.
`low_start_reasons` lists the rules that matched, even when `low_start` was sent explicitly.

`baby_outcome: "lost"` at enrolment applies the same bereavement rule as the baby-outcome update
(see Baby outcome below).
No other field is accepted: **no name, phone, address or photo is stored.**

```json
{"mother_id": "M-7QK2ZD", "token": "<token>", "link_code": "7KM2QZ9D", "discharge_date": "2026-12-10", "low_start": true,
 "low_start_reasons": ["preterm", "birth weight below 1500 g", "7 or more days in SNCU"]}
```

The token and `link_code` are shown **only in this response**. The QR code is just the
`link_code` string (the app draws it). The code works once and expires after 7 days.

**Consent flags are recorded only.** Nothing in the app uses `consent_keep_recordings` or
`consent_training_use` yet: audio is always deleted, and nothing is used for training.

Errors: `401` · `403` (on_call_phc) · `422` `{"detail": "care-team consent is required to enrol"}`,
`{"detail": "discharge_date cannot be in the future"}`, or a missing, wrong or extra field.

## Link her phone

`POST /mother/link` · auth: none (the code is the proof)

```json
{"link_code": "7KM2QZ9D"}
```

```json
{"mother_id": "M-7QK2ZD", "token": "<token>"}
```

Use the token as `Authorization: Bearer <token>`. **Her PIN is set and checked on her phone only;
the server has no mother PIN.** Errors: `400` `{"detail": "That code is not valid. Ask your care
team for a new one."}` for a wrong, used or expired code · `429` after 5 wrong codes from one IP
address (5 minutes; mothers behind the same Wi-Fi share this limit, and it resets on restart) · `422`.

## Community mothers (self sign-up)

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

## Clinic directory

`GET /clinics?district=Sample District A` · auth: any valid **mother** token · optional `district`
(case does not matter). Rate limit: 30 requests a minute per IP address, then `429`.

```json
[{"name": "Sample Primary Health Centre", "area": "Sample Area 1", "district": "Sample District A",
  "phone": "+91 00000 00001", "hours": "Mon-Sat 9:00-16:00 (sample)", "kind": "PHC", "verified": false}]
```

`kind` is `PHC`, `hospital` or `counselling`. The list comes from `backend/data/clinics.yaml` (edit that
file, not the code). **All 5 entries are SAMPLES with `verified: false`. Do not present an unverified
clinic as real**: show the flag, and set `verified: true` only after a person has phoned and checked it.

## Demo login shortcut (demo only)

> **Demo only. Never enable `MINDMOM_DEMO` in a real deployment.** Without `MINDMOM_DEMO=1` both
> routes answer `404 {"detail": "Not Found"}`, as if they did not exist.

`GET /demo/accounts` · auth: none. Returns the seeded demo mothers, ids and labels only, no tokens:

```json
[{"id": "DEMO-DAY1", "label": "Day 1"}, {"id": "DEMO-DAY7", "label": "Day 7"}, ...]
```

Labels: Day 1, Day 7, Day 14, Day 40, Low start, Silent, Voice, Readmitted (only those that were seeded).

`POST /demo/login` · auth: none

```json
{"id": "DEMO-DAY7"}
```

```json
{"mother_id": "DEMO-DAY7", "token": "<token>"}
```

Same shape as `POST /mother/link`. Only the eight seeded demo ids work; any other id (including a real
mother) gets the same `404 Not Found` and never a token. It shares the `/mother/link` limit: `429` after
5 wrong tries from one IP address (5 minutes, resets on restart).

## SNCU cohort list

`GET /staff/sncu/mothers` · auth: any staff

```json
[{"mother_id": "DEMO-SILENT", "days_postpartum": 20, "low_start": false, "low_start_reasons": [],
  "hospital": "DEMO SNCU", "baby_outcome": "home", "last_diary_at": "2026-12-07T10:00:00Z",
  "days_silent": 4, "open_alert_level": "MONITOR", "epds_due": {"due": true, "reason": "day 14 check"},
  "linked": false}]
```

Enrolled mothers only. No names, phones or diary text. Sorted by highest open alert, then
`days_silent`. Staff have no hospital attribute yet, so **every staff member sees every hospital**.

## Baby outcome

`PATCH /staff/mother/{id}/baby-outcome` · auth: nurse, asha or doctor

```json
{"baby_outcome": "readmitted"}
```

```json
{"mother_id": "M-7QK2ZD", "baby_outcome": "readmitted", "low_start": true,
 "low_start_reasons": ["baby readmitted"], "bereavement": false}
```

Every change is in the audit log with who made it. **Team rules, not validated, need clinician review:**

- `readmitted`: `low_start` becomes true, so the day 7 EPDS check applies.
- `lost` (here or at enrolment): `bereavement` becomes true, one `REFER` alert of kind `bereavement` is raised ("Baby
  outcome recorded as lost: clinician contact recommended"), and the two check-in questions about
  the baby (enjoyment, sleep difficulty) are no longer asked. The self-harm question is always
  asked. No message is sent to her. It follows the normal closed loop and is never closed
  automatically. Changing the outcome back keeps both the alert and the flag. Each mother gets at
  most one bereavement alert.
- `home`: only the value is stored.

**There is still no real SMS or phone call.** Errors: `401` · `403` · `404` · `422`.

## SNCU summary

`GET /staff/sncu/summary` · auth: nurse, asha or doctor

```json
{"enrolled": 8, "linked": 0, "low_start": 2, "epds_completed_14_days": 0,
 "open_alerts": {"EMERGENCY": 0, "REFER": 0, "MONITOR": 2}, "alerts_closed_with_outcome": 0,
 "median_hours_to_acknowledge": null, "mothers_silent_3_plus_days": 1,
 "generated_at": "2026-12-11T10:00:00Z"}
```

Counts only, about **enrolled** mothers, so it can show fewer alerts than `/queue`.

## The alert object

```json
{"id": 1, "mother_id": "DEMO-M1", "level": "EMERGENCY", "status": "acknowledged",
 "entry_id": 1, "epds_id": null, "note": null, "why_flagged": null,
 "created_at": "2026-12-10T15:41:44.033714Z",
 "acknowledged_by": "Demo Dr. Rao", "acknowledged_at": "2026-12-10T15:43:07.171134Z",
 "escalated_at": "2026-12-10T15:42:45.782074Z",
 "outcome": null, "dismissed_by": null, "dismiss_reason": null, "kind": null, "stale": false}
```

`kind` is `"voice"`, `"missed_days"`, `"bereavement"` or `null` (diary and EPDS alerts, and rows made before `kind`
existed). `stale: true` means: the reason for this alert is no longer there, please review it.
**Nothing auto-closes.** Only a named person closes or dismisses an alert.

**Stale rules** (checked about once a minute, and after each voice clip; not-closed alerts only):

- A `voice` alert becomes stale when she has no low clip in the last 7 calendar days, or her newest
  EPDS since the alert is `ROUTINE` with no low clip after it. A system note is added. If the voice
  change fires again, `stale` goes back to `false` with another note.
- A `missed_days` alert becomes stale when she writes a diary entry after it.

**Missed days:** a mother who gave care-team consent, from day 1 to day 56 after discharge, with no
diary entry for 3 days or more (counted from discharge if she never wrote) gets one quiet `MONITOR`
alert of kind `missed_days`, at most one per 7 days. Only diary entries and check-in answers count
as writing; voice clips and EPDS answers do not. Quiet means: no escalation, no push, no SMS, no
on-call list, and nothing is shown to her.

`status`: `open` → `acknowledged` → `contacted` → `booked` → `attended` → `outcome`, or `dismissed`.
Here `why_flagged` is text for EPDS alerts and `null` otherwise. `/queue` sends an object instead.

## Alerts

`GET /alerts?status=open` · auth: staff

`status` is any value above (default `open`). Order: EMERGENCY, REFER, MONITOR, newest first.
Request: no body. Response: a list of alert objects. An unknown `status` returns `[]`.

## Escalated alerts

`GET /alerts/escalated` · auth: staff

EMERGENCY alerts still `open` after `escalate_after_minutes`, and REFER alerts after
`escalate_refer_hours`. MONITOR alerts never escalate. Request: no body. Response: a list of alert objects with `escalated_at` set.

## On-call list

`GET /on_call_list` · auth: staff (only your own; on-call staff receive escalations)

```json
[{"id": 3, "alert_id": 3, "created_at": "2026-12-10T15:42:45.789879Z"}]
```

**This is an in-app list plus a server log line. It is NOT a real SMS or phone call.**
Nobody is told unless their app asks for this list, so do not describe it as paging a doctor.

## Queue

`GET /queue` · auth: staff

Every alert not yet closed (`outcome` or `dismissed`). EMERGENCY, then REFER, then MONITOR; longest waiting first.
Each item is an alert object whose `why_flagged` is:

```json
{"reason": null, "matched_phrases": ["want to die"], "voice_trigger": false, "epds": null,
 "tracking_score": 1, "mismatch": null, "statement": "Screening flag, not a diagnosis", "sncu": null}
```

`sncu` is `null`, or the stored SNCU discharge facts, for example
`{"hospital": "Demo SNCU (synthetic)", "preterm": true, "birth_weight_g": 1200, "sncu_days": 18,
"delivery_type": "caesarean", "delivery_complications": true, "baby_outcome": "home"}`.
Only facts that were recorded appear. Her age is never shown here.

A voice alert also has a `voice` key:

```json
{"reason": "Voice change vs her own baseline (pilot signal, not a diagnosis)", "matched_phrases": [],
 "voice_trigger": true, "epds": null, "tracking_score": 0, "mismatch": null,
 "statement": "Screening flag, not a diagnosis",
 "voice": {"fire": true, "reason": "3_low_clips_in_7_days", "low_clip_count": 3,
           "clips": [{"recorded_at": "2026-12-09T10:00:00Z", "usable": true, "abstain_reason": null,
                      "p_voice_concern": 0.86,
                      "z": {"pitch_spread_st": -5.0, "pause_share": 5.0, "speech_rate": -3.9, "energy_db": -2.7},
                      "top_movers": ["pitch_spread_st", "pause_share", "speech_rate", "energy_db"]}]}}
```

`voice` and `voice_trigger` are worked out when you ask, so an old alert can later show `false`.
`voice.clips` are the last 7 days; `z` is `null` and `top_movers` is empty when she had no baseline.

`epds` is `null` or `{"total": 14, "item10_points": 0, "level": "REFER", "provisional": false}`.
**Always show `statement`.** `reason` is the EPDS, voice or check-in text, `null` for diary alerts.

A voice trigger creates a MONITOR alert (no `entry_id`, no `epds_id`), at most one per mother per
7 days, with `why_flagged` "Voice change vs her own baseline (pilot signal, not a diagnosis)".

`mismatch` is `null` or "Answers and diary differ: check gently". After an EPDS, a mismatch creates a
MONITOR alert with that text as `why_flagged`, unless she already has an unclosed alert, which then
shows it in `mismatch`.

## Acknowledge

`POST /alerts/{alert_id}/acknowledge` · auth: doctor or on_call_phc

Request: **no body**. The name comes from the token. Response: the alert object.

Errors: `403` · `404` `{"detail": "Alert not found"}` · `409` `{"detail": "Alert is already acknowledged"}`.

## Advance one step

`POST /alerts/{alert_id}/advance` · auth: doctor or on_call_phc

```json
{"note": "spoke on phone", "to": "contacted"}
```

Response: the alert object. `note` is required. `to` is optional but recommended: it stops a double tap
moving two steps. For the last step (`attended` → `outcome`) also send `outcome`:
`helped`, `referred_on`, `declined` or `lost_to_followup`.

`declined` and `lost_to_followup` may be sent from `acknowledged`, `contacted`, `booked` or `attended`
and close the alert at once. `helped` and `referred_on` need `attended`. From `open` you get `409`.

Errors: `403` · `404` · `409` `{"detail": "Steps cannot be skipped: the next step is contacted"}` or alert closed ·
`422` empty note, or `outcome` missing or sent too early.

## Dismiss

`POST /alerts/{alert_id}/dismiss` · auth: doctor

```json
{"reason": "duplicate entry"}
```

Response: the alert object with `status: "dismissed"`.

Errors: `403` · `404` · `409` already closed, or an EMERGENCY alert not yet acknowledged · `422` empty reason.

## Notes

`GET /alerts/{alert_id}/notes` and `POST /alerts/{alert_id}/notes` · auth: staff

```json
{"note": "visited at home"}
```

```json
[{"by": "Demo Nurse", "note": "visited at home", "created_at": "2026-12-10T15:43:07.076962Z"}]
```

`POST` returns `{"alert_id": 1, "by": "Demo Nurse", "note": "visited at home"}`.

Errors: `404` · `422` empty note.

## Emergency banner

`GET /mother/{mother_id}/banner` · auth: **her own mother session token, or any staff token**

The app must keep her token after it is closed, or the banner cannot be shown.

Request: no body. Ask on every app start and while the app is open.

```json
{"active": true, "message": "We're here with you. Please talk to someone now.",
 "helplines": [{"name": "Tele MANAS", "number": "14416"}, {"name": "Emergency", "number": "112"}]}
```

```json
{"active": false, "message": null, "helplines": []}
```

Active while any EMERGENCY alert of hers has no named acknowledgement.

Errors: `401` no valid token · `403` `{"detail": "This token belongs to another mother"}`.

## Thresholds

`GET /config/thresholds` · auth: none. **Show these on the staff screen.**

```json
{"escalate_after_minutes": 1, "escalate_refer_hours": 24, "demo_mode": true, "epds_refer": 13, "epds_monitor": 10,
 "tracking_score_monitor": 4, "voice_low_clips": 3, "voice_days": 7, "voice_min_baseline_clips": 5,
 "voice_min_duration_s": 15, "voice_blues_gate_days": 14}
```

`escalate_after_minutes` (EMERGENCY) is 10 normally, 1 in demo mode. `escalate_refer_hours` (REFER)
is 24 by default. MONITOR never escalates. Errors: none.

## Adaptive check-in questions

`GET /checkin/adaptive/{mother_id}` · auth: **her own mother session token**

Request: no body. A score of 4 or more also creates a MONITOR alert.

```json
{"questions": [
   {"topic": "enjoyment", "question": "What was a nice moment with your baby this week?", "direct": false},
   {"topic": "thoughts of self-harm", "question": "Have you had any thoughts of hurting yourself or ending your life?", "direct": true}],
 "covered": [{"topic": "self-blame", "signal": "concerning"}, {"topic": "anxiety", "signal": "concerning"}],
 "tracking_score": 4,
 "label": "tracking score, not a validated score"}
```

(Lists are shortened here.) Send each answer to the endpoint below.

Errors: `401` no or bad mother token · `403` another mother's token.

## Answer a check-in question

`POST /checkin/adaptive/{mother_id}/answer` · auth: **her own mother session token**

```json
{"topic": "thoughts of self-harm", "answer": "sometimes"}
```

```json
{"entry_id": 5, "level": "EMERGENCY", "screen": "emergency",
 "message": "We're here with you. Please talk to someone now.",
 "helplines": [{"name": "Tele MANAS", "number": "14416"}, {"name": "Emergency", "number": "112"}]}
```

- `topic` is the `topic` string from the question. `answer` is her words, or the button she tapped.
- **Self-harm:** only `"never"` (any capitals) is calm. Anything else, including `"no"`, `""` or `null`,
  is `EMERGENCY`: alert, banner and helplines. **Offer a button that sends exactly `never`.**
- Every answer goes through the safety gate. Other topics count toward the tracking score;
  at 4 or more a MONITOR alert is created.
- An answer the gate rates `MONITOR` creates the same quiet, deduplicated alert as
  [Diary](#diary): `screen` stays `"normal"`, with no emergency screen and no escalation.

Errors: `401` no mother session · `403` another mother's token · `422` unknown `topic` or missing field.

## EPDS due

`GET /checkin/due/{mother_id}` · auth: **her own mother session token**

Request: no body.

```json
{"due": true, "reason": "tracking score is 4 or more",
 "source": "Cox, J.L., Holden, J.M., and Sagovsky, R. 1987. Detection of postnatal depression: Development of the 10-item Edinburgh Postnatal Depression Scale. British Journal of Psychiatry 150:782-786."}
```

`reason` is for staff screens. Errors: `401` no or bad mother token · `403` another mother's token.

## EPDS form

`GET /checkin/epds/form?lang=en` · auth: none

`lang` is `en` (default) or `kn`. Show `instructions`, `stem`, all 10 items with options in the
given order, and `source` (`attribution_required` is `true`). No points are sent.

Request: no body. Response (one item of 10 shown):

```json
{"language": "en",
 "instructions": "As you are pregnant or have recently had a baby, we would like to know how you are feeling. Please check the answer that comes closest to how you have felt IN THE PAST 7 DAYS, not just how you feel today.",
 "stem": "In the past 7 days:",
 "items": [{"number": 1, "text": "I have been able to laugh and see the funny side of things",
            "options": ["As much as I always could", "Not quite so much now", "Definitely not so much now", "Not at all"]}],
 "source": "Cox, J.L., Holden, J.M., and Sagovsky, R. 1987. Detection of postnatal depression: Development of the 10-item Edinburgh Postnatal Depression Scale. British Journal of Psychiatry 150:782-786.",
 "attribution_required": true}
```

**`kn` today is a draft:** the response also has `"validated": false` and
`"label": "Team translation, not yet validated"`. The app **must show that label** and the `source`.

Errors: `404` `{"available": false, "reason": "validated wording pending"}` (no form ready) ·
`404` `{"available": false, "reason": "unknown language"}`.

## EPDS submit

`POST /checkin/epds` · auth: **mother session**

`answers` holds 10 numbers, one per item in order: the position of the option she chose
(0 = top, 3 = bottom). All 10 are required. `lang` (`en` or `kn`, the form she saw) is required. Do not send `mother_id`.

```json
{"lang": "en", "answers": [0, 0, 2, 1, 3, 3, 3, 3, 3, 3]}
```

```json
{"epds_id": 1, "total": 2, "item10_points": 0, "flag": false, "level": "ROUTINE", "screen": "normal", "provisional": false,
 "clinician_note": "Answers and diary differ: check gently",
 "source": "Cox, J.L., Holden, J.M., and Sagovsky, R. 1987. Detection of postnatal depression: Development of the 10-item Edinburgh Postnatal Depression Scale. British Journal of Psychiatry 150:782-786."}
```

Total 13 or more: `REFER`. 10 to 12: `MONITOR` (`screen` stays `normal`). Item 10 above 0: always
`EMERGENCY`, with `message` and `helplines` as in the diary response.

Errors: `401` `{"detail": "Mother session required"}` · `422` fewer or more than 10 answers,
a value outside 0 to 3, a missing or unknown `lang`, or any extra field such as `mother_id`.

`provisional` is `true` for the Kannada draft: the total is computed but not validated. Item 10 works the same.
