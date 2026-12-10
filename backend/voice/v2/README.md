# backend/voice/v2 — the voice channel (hand-off)

Voice v2 answers one question: **"Has her voice changed from how it normally
sounds?"** It never asks "does she sound depressed", and it only ever compares
her with **her own** baseline (decision D1).

> **Say this, not that.** Say *"voice change from her own baseline, a pilot
> signal"* and *"screening support"*. Never say *"detects depression"*,
> *"diagnoses"*, or that the doctor is paged.

---

## 1. The two functions

```python
from backend.voice.v2 import analyse_clip, should_voice_monitor

result = analyse_clip(audio_path, baseline_clips, language=None)
decision = should_voice_monitor(clips, days_postpartum, now=None)
```

Both are **pure**: plain dicts in, plain dicts out. No database, no network,
and no import of `backend.db`, `backend.main`, `backend.loop`, `backend.auth`
or `backend.safety` — a test scans the source to keep it that way (D13).

### `analyse_clip(audio_path, baseline_clips, language=None)`

`audio_path` is the **16 kHz mono WAV** Debangshu's `/voice` endpoint produces
with ffmpeg (and deletes afterwards). `baseline_clips` is her stored clips from
the **last 56 days** — pass only *previously stored* clips, never the one being
measured. `language` is kept for signature compatibility and is **intentionally
unused**: the four features are language independent (D13).

Returns exactly these 8 keys:

```python
{
  "usable":           False,
  "abstain_reason":   "duration_under_15s",   # None when usable
  "duration_s":       12.4,
  "features":         {},                     # the 4 features when measured
  "z":                {},                     # plain z per feature
  "p_voice_concern":  None,                   # 0.0 - 1.0 when usable
  "top_movers":       [],                     # feature names, biggest first
  "engine":           "voice_v2",
}
```

**Abstain is never a low score.** Every failure returns `usable=False` and a
reason. The full list:

| reason | which gate |
|---|---|
| `unreadable_audio` | file missing or not a readable WAV |
| `duration_under_15s` | gate 1 — shorter than 15 s (D10) |
| `level_range_under_10db` | gate 2 — level-range proxy under 10 dB (D10) |
| `not_enough_speech` | gate 3 — under 5 s of speech or under 20% of the clip |
| `pitch_unmeasurable` | fewer than 10 voiced frames |
| `analysis_error` | anything unexpected: we abstain rather than guess |
| `baseline_below_5_clips` | fewer than 5 usable baseline clips (D11) |

When the audio was measured but there is no baseline yet, `features` is still
filled in (only `z`, `p_voice_concern` and `top_movers` stay empty).

### `should_voice_monitor(clips, days_postpartum, now=None)`

Returns exactly 3 keys: `{"fire", "reason", "low_clip_count"}`.

It fires only when **all** of these hold (D4, D7):

* at least **3 low clips** (`p_voice_concern >= 0.6`) inside the last
  **7 calendar days** (today included, so `today-6 .. today`);
* at least **5 usable clips** — her baseline exists;
* `days_postpartum` **above 14** (the blues gate stops voice MONITOR on
  purpose. It never touches the safety gate, EPDS or the check-in — D7).

`reason` is one of `blues_gate_days_postpartum_le_14`,
`baseline_below_5_usable_clips`, `low_clips_below_3_in_7_days`, or
`3_low_clips_in_7_days` when `fire` is True.

**This function never closes anything (D6).** When the change stops,
`low_clip_count == 0` over the window — add the note *"voice change no longer
present, please review and close"*, mark it stale, and let a human close it.

> Note: v1's `backend/voice/trigger.py` used a rolling `now - 7 days`. v2 uses
> **7 calendar days** as written in decision D4. If you want them identical,
> tell Shreyas before merging.

---

## 2. The clip dictionary

`baseline_clips` and `clips` are lists of the **same dict** your adapter stores.
Required keys — anything else is ignored:

```python
{
  "recorded_at": datetime(2026, 12, 9, 10, 15, 0),  # naive = UTC (SQLite rule)
  "usable": True,
  "features": {
    "pitch_spread_st": 8.4,   # p95 - p5 of f0, semitones
    "pause_share": 0.24,      # 0.0 - 1.0
    "speech_rate": 5.1,       # syllable nuclei per second of speech
    "energy_db": -31.2        # overall RMS, dBFS
  },
  "p_voice_concern": 0.17,
}
```

That is exactly the shape Debangshu's adapter was built against
(`recorded_at`, `usable`, `features`, `p_voice_concern`) — **no difference.**

Datetime rule: a **naive** datetime is read as UTC, an aware one is converted
to UTC first, and an ISO string is accepted too. Same rule for `now`.

---

## 3. How the numbers are made

**Gates (D10)** — run first, in this order; first failure wins:

| gate | threshold |
|---|---|
| duration | ≥ 15 s (recorder UI targets 20 s — D14) |
| level range | ≥ 10 dB, p95−p5 of 50 ms frame levels. **A proxy, not a true SNR** |
| enough speech | ≥ 5 s of speech **and** ≥ 20% of the clip (speech = noise floor p10 + 12 dB) |
| pitch | ≥ 10 voiced frames |

**Features (D9)** — pitch via parselmouth (`to_pitch_ac`, not pyin, which was
too slow), the rest via numpy. Four features only:

`pitch_spread_st` = `12·log2(p95/p5)` of f0 · `pause_share` = 1 − speech
fraction · `speech_rate` = nuclei (envelope peaks ≥ 120 ms apart) ÷ speech
seconds · `energy_db` = overall RMS in dBFS.

**Baseline (D11)** — median and MAD per feature over her own usable clips from
the last 56 days.

* fewer than 5 usable clips → abstain;
* z = (value − median) / floor, **clipped at ±5**;
* floor = max(MAD, **10% of |median|**, 1e-6);
* once she has **5 non-low** clips, only clips with `p < 0.6` build the
  baseline, so a low period is not absorbed into her normal; before that,
  every usable clip counts.

**Concern score (D12)** —

```
signed z  = (-z_pitch, +z_pause, -z_rate, -z_energy)
raw       = 0.25 * sum(signed z)          # i.e. the mean signed z
p         = sigmoid(raw - 0.6)            # mean signed z ≈ 1.0  ->  p ≈ 0.6
```

A clip is **low** when `p >= 0.6`. The 0.6 offset is an **uncalibrated guess**
until a pilot — say so if anyone asks.

**What voice is allowed to do:** voice alone can only raise a **quiet
MONITOR** — a row in the Watch section and a detail page with the per-feature
z-scores. Never REFER, never EMERGENCY, no push, no SMS, no badge, never shown
to family (D3, D5). That limit is enforced in `loop.py`, not here.

---

## 4. CLI

```bash
# one clip against her stored baseline
python -m backend.voice.v2.cli /path/outside/repo/clip.wav --baseline-json baseline.json

# one clip against the scripted SYNTHETIC day-40 mother, plus the monitor decision
python -m backend.voice.v2.cli /path/outside/repo/clip.wav --demo-fixture --days-postpartum 40
```

Prints JSON (`--compact` for one line). `elapsed_s` in the output is the timing
evidence for the PR. **The WAV must live outside the repo** (D15).

## 5. Gate table (PR check V3)

```bash
python -m backend.voice.v2.gate_table /path/outside/repo/fresh_clips
```

Prints a markdown table: `clip | duration_s | level_range_db | speech_s |
speech_frac | gate`, plus how many passed. Fresh 20 s+ clips are the point —
the old volunteer clips are all under 7 s and abstain on duration by design
(D14).

## 6. Demo fixture

`demo_day40.json` is a **scripted, SYNTHETIC day-40 mother**: 8 normal clips,
3 flat (low) clips inside the last 7 days, 1 clip that was too short to
measure. No real person is in it. `days_ago` is turned into `recorded_at` by
`load_demo_fixture(now=...)`.

```python
from backend.voice.v2.fixtures import demo_monitor
fixture, decision = demo_monitor()     # decision["fire"] is True
```

## 7. Tests

```bash
python -m pytest tests/test_voice_v2.py -q
```

42 tests, about 1 s. **No audio is committed**: every WAV is generated by
`backend/voice/v2/synth.py` into pytest's temp folder (D15). Real clips stay on
the laptop, outside the repo, and are never shared in chat or online tools.

## 8. What is NOT here (do not claim it)

Speaker verification · speech-to-text · any trained model · CUSUM · on-device
ASR · SHAP/GBDT · calibrated thresholds · validation on real mothers. The
`p_voice_concern` offset, the gate thresholds and the 7-day rule are design
choices, not measured results (D8, D18).
