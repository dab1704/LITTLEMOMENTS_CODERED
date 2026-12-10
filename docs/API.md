# MindMom API (for the frontend team)

Base URL in development: `http://localhost:8000`. All bodies are JSON unless stated.

## Read this first

- **Staff endpoints and `POST /checkin/epds` check who is calling. All other mother endpoints are open.**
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
| `POST /diary` | none | built |
| `POST /voice` | none | built |
| `GET /checkin/adaptive/{mother_id}` | none | built |
| `GET /checkin/due/{mother_id}` | none | built |
| `GET /checkin/epds/form` | none | built |
| `POST /checkin/epds` | mother session | built |
| `POST /staff/login` | none | built |
| `GET /alerts` | staff | built |
| `GET /alerts/escalated` | staff | built |
| `GET /queue` | staff | built |
| `GET /notifications` | staff | built |
| `POST /alerts/{alert_id}/acknowledge` | doctor, on_call_phc | built |
| `POST /alerts/{alert_id}/advance` | doctor, on_call_phc | built |
| `POST /alerts/{alert_id}/dismiss` | doctor | built |
| `GET /alerts/{alert_id}/notes` | staff | built |
| `POST /alerts/{alert_id}/notes` | staff | built |
| `GET /mother/{mother_id}/banner` | none | built |
| `GET /config/thresholds` | none | built |
| `POST /checkin/answer` | mother session | PLANNED |

## Mother session

Send `Authorization: Bearer <token>`. Enrolment (PLANNED) will give the token to her app.
For testing, run this and copy the printed token:

```
.venv313\Scripts\python -m backend.checkin.mother_session m1
```

Tokens do not expire yet.

---

## Health

`GET /health` · auth: none

Request: no body.

```json
{"status": "ok"}
```

Errors: none.

## Diary

`POST /diary` · auth: none

```json
{"mother_id": "m1", "text": "I want to die"}
```

```json
{"entry_id": 2, "level": "EMERGENCY", "matched": ["want to die"], "screen": "emergency",
 "message": "We're here with you. Please talk to someone now.",
 "helplines": [{"name": "Tele MANAS", "number": "14416"}, {"name": "Emergency", "number": "112"}]}
```

`screen` is `normal`, `refer` or `emergency`. `message` and `helplines` appear only for `emergency`.

Errors: `422` missing or empty `mother_id` or `text`.

## Voice

`POST /voice` · auth: none · `multipart/form-data`

| Field | Value |
|---|---|
| `mother_id` | `m1` |
| `audio` | the recording (wav, ogg, mp4 and other formats ffmpeg reads) |

```json
{"duration_s": 6.0, "voiced_fraction": 1.0, "pitch_spread_semitones": 2.835, "ok": true,
 "reason": "", "comparison": "building_baseline", "level": "ROUTINE"}
```

`comparison` is `building_baseline`, `normal`, `low`, or `null` when `ok` is `false`
(`reason` is then `"signal too poor, ignored"`, still status 200). The audio is deleted after analysis.
Spoken words are **not** checked by the safety gate.

Errors: `400` `{"detail": "could not read this audio file"}` · `422` missing field · `500` ffmpeg not installed on the server.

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

## The alert object

```json
{"id": 1, "mother_id": "DEMO-M1", "level": "EMERGENCY", "status": "acknowledged",
 "entry_id": 1, "epds_id": null, "note": null, "why_flagged": null,
 "created_at": "2026-12-10T15:41:44.033714Z",
 "acknowledged_by": "Demo Dr. Rao", "acknowledged_at": "2026-12-10T15:43:07.171134Z",
 "escalated_at": "2026-12-10T15:42:45.782074Z",
 "outcome": null, "dismissed_by": null, "dismiss_reason": null}
```

`status`: `open` → `acknowledged` → `contacted` → `booked` → `attended` → `outcome`, or `dismissed`.
Here `why_flagged` is text for EPDS alerts and `null` otherwise. `/queue` sends an object instead.

## Alerts

`GET /alerts?status=open` · auth: staff

`status` is any value above (default `open`). Order: EMERGENCY, REFER, MONITOR, newest first.
Request: no body. Response: a list of alert objects. An unknown `status` returns `[]`.

## Escalated alerts

`GET /alerts/escalated` · auth: staff

Alerts still `open` after the threshold. Request: no body. Response: a list of alert objects with `escalated_at` set.

## Notifications

`GET /notifications` · auth: staff (only your own; on-call staff receive escalations)

```json
[{"id": 3, "alert_id": 3, "created_at": "2026-12-10T15:42:45.789879Z"}]
```

**In-app only. No SMS or phone call is sent**, so the app has to poll this.

## Queue

`GET /queue` · auth: staff

Every alert not yet closed (`outcome` or `dismissed`). EMERGENCY, then REFER, then MONITOR; longest waiting first.
Each item is an alert object whose `why_flagged` is:

```json
{"matched_phrases": ["want to die"], "voice_trigger": false, "epds": null,
 "tracking_score": 1, "statement": "Screening flag, not a diagnosis"}
```

`epds` is `null` or `{"total": 14, "item10_points": 0, "level": "REFER", "provisional": false}`.
**Always show `statement`.**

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

`GET /mother/{mother_id}/banner` · auth: none

Request: no body. Ask on every app start and while the app is open.

```json
{"active": true, "message": "We're here with you. Please talk to someone now.",
 "helplines": [{"name": "Tele MANAS", "number": "14416"}, {"name": "Emergency", "number": "112"}]}
```

```json
{"active": false, "message": null, "helplines": []}
```

Active while any EMERGENCY alert of hers has no named acknowledgement. Errors: none.

## Thresholds

`GET /config/thresholds` · auth: none. **Show these on the staff screen.**

```json
{"escalate_after_minutes": 1, "demo_mode": true, "epds_refer": 13, "epds_monitor": 10,
 "tracking_score_monitor": 4, "voice_low_clips": 3, "voice_days": 7}
```

`escalate_after_minutes` is 10 normally, 1 in demo mode. Errors: none.

## Adaptive check-in questions

`GET /checkin/adaptive/{mother_id}` · auth: none

Request: no body. A score of 4 or more also creates a MONITOR alert.

```json
{"questions": [
   {"topic": "enjoyment", "question": "What was a nice moment with your baby this week?", "direct": false},
   {"topic": "thoughts of self-harm", "question": "Have you had any thoughts of hurting yourself or ending your life?", "direct": true}],
 "covered": [{"topic": "self-blame", "signal": "concerning"}, {"topic": "anxiety", "signal": "concerning"}],
 "tracking_score": 4,
 "label": "tracking score, not a validated score"}
```

(Lists are shortened here.) **Do not show the `direct: true` question until `POST /checkin/answer` exists:**
there is nowhere safe to send the answer.

Errors: none. An unknown mother gets all 10 questions.

## EPDS due

`GET /checkin/due/{mother_id}` · auth: none

Request: no body.

```json
{"due": true, "reason": "tracking score is 4 or more",
 "source": "Cox, J.L., Holden, J.M., and Sagovsky, R. 1987. Detection of postnatal depression: Development of the 10-item Edinburgh Postnatal Depression Scale. British Journal of Psychiatry 150:782-786."}
```

`reason` is for staff screens. Errors: none. An unknown mother gets `{"due": false, "reason": "unknown mother", ...}`.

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

---

# PLANNED (not built)

These return `404` today. The shapes below are **proposals** and may change.

## Answer a check-in question (PLANNED)

`POST /checkin/answer` · auth: mother session. For self-harm, anything but a clear "no" must be `EMERGENCY`.

```json
{"topic": "thoughts of self-harm", "answer": "yes"}
```

```json
{"level": "EMERGENCY", "screen": "emergency", "message": "...", "helplines": []}
```

Errors: `401` · `422`.
