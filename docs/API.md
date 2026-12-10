# MindMom API (for the frontend team)

Base URL in development: `http://localhost:8000`. All bodies are JSON unless stated.

## Read this first

- **Only `POST /checkin/epds` checks who is calling.** Every other endpoint is open. Do not use real patient data yet.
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
| `GET /alerts` | none (needs staff login) | built |
| `POST /alerts/{alert_id}/acknowledge` | none (needs staff login) | built |
| `GET /checkin/adaptive/{mother_id}` | none | built |
| `GET /checkin/due/{mother_id}` | none | built |
| `GET /checkin/epds/form` | none | built |
| `POST /checkin/epds` | mother session | built |
| `POST /staff/login` | none | PLANNED |
| `GET /queue` | staff | PLANNED |
| `POST /checkin/answer` | mother session | PLANNED |
| `GET /banner` | mother session | PLANNED |
| `GET /thresholds` | staff | PLANNED |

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

## Alerts

`GET /alerts?status=open` · auth: none (staff login PLANNED)

`status` is `open` (default) or `acknowledged`. Order: EMERGENCY, REFER, MONITOR, newest first.

Request: no body.

```json
[{"id": 2, "level": "EMERGENCY", "status": "open", "entry_id": 2, "epds_id": null, "note": null,
  "created_at": "2026-12-10T15:08:08.654563Z", "acknowledged_by": null, "acknowledged_at": null}]
```

`entry_id` is set for a diary alert, `epds_id` for an EPDS alert. **There is no `mother_id` yet.**

Errors: none. An unknown `status` returns `[]`.

## Acknowledge an alert

`POST /alerts/{alert_id}/acknowledge` · auth: none (staff login PLANNED)

```json
{"by": "Dr. Rao"}
```

```json
{"id": 1, "level": "MONITOR", "status": "acknowledged", "entry_id": 1, "epds_id": null, "note": null,
 "created_at": "2026-12-10T15:08:08.635010Z",
 "acknowledged_by": "Dr. Rao", "acknowledged_at": "2026-12-10T15:08:08.785967Z"}
```

Errors: `404` `{"detail": "Alert not found"}` · `409` `{"detail": "Alert is already acknowledged"}` · `422` empty `by`.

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

Errors: `404` `{"available": false, "reason": "validated wording pending"}` (`kn` today) ·
`404` `{"available": false, "reason": "unknown language"}`.

## EPDS submit

`POST /checkin/epds` · auth: **mother session**

`answers` holds 10 numbers, one per item in order: the position of the option she chose
(0 = top, 3 = bottom). All 10 are required. Do not send `mother_id`.

```json
{"answers": [0, 0, 2, 1, 3, 3, 3, 3, 3, 3]}
```

```json
{"epds_id": 1, "total": 2, "item10_points": 0, "flag": false, "level": "ROUTINE", "screen": "normal",
 "clinician_note": "Answers and diary differ: check gently",
 "source": "Cox, J.L., Holden, J.M., and Sagovsky, R. 1987. Detection of postnatal depression: Development of the 10-item Edinburgh Postnatal Depression Scale. British Journal of Psychiatry 150:782-786."}
```

Total 13 or more: `REFER`. 10 to 12: `MONITOR` (`screen` stays `normal`). Item 10 above 0: always
`EMERGENCY`, with `message` and `helplines` as in the diary response.

Errors: `401` `{"detail": "Mother session required"}` · `422` fewer or more than 10 answers,
a value outside 0 to 3, or any extra field such as `mother_id`.

---

# PLANNED (not built)

These return `404` today. The shapes below are **proposals** and may change.

## Staff login (PLANNED)

`POST /staff/login` · auth: none

```json
{"username": "dr.rao", "password": "..."}
```

```json
{"token": "...", "name": "Dr. Rao", "role": "counsellor"}
```

Errors: `401` wrong username or password · `422`.

## Queue (PLANNED)

`GET /queue` · auth: staff. Ranked list of who to call first, and why. Until then use `GET /alerts`.

Request: no body.

```json
[{"mother_id": "m1", "level": "REFER", "reasons": ["EPDS total 14"], "alert_ids": [3]}]
```

Errors: `401`.

## Answer a check-in question (PLANNED)

`POST /checkin/answer` · auth: mother session. For self-harm, anything but a clear "no" must be `EMERGENCY`.

```json
{"topic": "thoughts of self-harm", "answer": "yes"}
```

```json
{"level": "EMERGENCY", "screen": "emergency", "message": "...", "helplines": []}
```

Errors: `401` · `422`.

## Emergency banner (PLANNED)

`GET /banner` · auth: mother session. Stays on until a named person acknowledges.

Request: no body.

```json
{"show": true, "message": "...", "helplines": [{"name": "Tele MANAS", "number": "14416"}]}
```

Errors: `401`.

## Thresholds (PLANNED)

`GET /thresholds` · auth: staff. The visible alert thresholds.

Request: no body.

```json
{"epds_refer": 13, "epds_monitor": 10, "tracking_score_monitor": 4, "voice_low_clips": 3, "voice_days": 7}
```

Errors: `401`.
