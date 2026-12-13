# Mayank recognition work: first controlled experiment

Branch: mayank/shruti-recognition, based on frozen 8a594da. Prinshu-owned files are unchanged. English only. No live route, safety, intent, replies or database changes. Keyword hints are experiment-only; production transcribe() still uses the baseline and remains disabled by default.

## Completed

- Added optional bounded English hints to tools/try_asr.py. At most 16 short words/phrases, normalised and deduplicated. No post-recognition auto-correction.
- Added --metrics-only, removing transcripts and filenames from the CLI output when selected.
- Added tools/benchmark_asr_runtime.py: model hash/version, clip hashes and generic IDs, durations, load/inference timing, median/nearest-rank p95, RSS, abstentions/errors/incomplete-call counts. No transcript persistence. Accuracy evaluation remains Prinshu's responsibility.
- Reject zero-duration WAV in the experiment tool. Core adapter excludes data/voice paths and closes both pipe ends if process spawning fails.
- Separate tests/test_asr_transcribe.py covers WAV validation, volunteer-path exclusion, bounded hints, raw hypothesis preservation, incomplete-run accounting, low-sample p95 warning, timeout teardown and spawn failure. Baseline tests/test_asr_intent.py was not edited.

## Frozen runtime baseline

Model: original Shruti .cact, cactus-compute 4.3.1, Apple-silicon CPU, two threads, forced English. The model checksum and aggregate runtime results are in ASR_RECOGNITION_RUNTIME.json. Audio and model remain outside Git.

20 repeats of a 19.967-second time-stretched synthetic English clip, in a fresh worker for each variant with runtime files already cached:

| Variant | Median inference | p95 inference | Peak process RSS |
| --- | --- | --- | --- |
| Baseline | 0.1612 s | 0.1834 s | 146.0 MiB |
| Hints: pain, headache | 0.1636 s | 0.1888 s | 145.9 MiB |

All 40 calls completed. These are laptop engine measurements, not end-to-end app latency, Render performance, natural-human accuracy or streaming latency. Variant order was fixed and should be alternated in further measurements.

## Development minimal-pair experiment

32 LOCAL SYNTHETIC development clips: 16 scripts, each quiet and with simulated low-pass random noise at 15 dB SNR. One macOS Aman en-IN synthetic voice only. These clips are not held-out human data and are not Prinshu's future evaluation set. Hypotheses/references remain in temporary local files; only the following aggregate findings are recorded here. This is a one-off sanity comparison, not a competing evaluation framework.

| Observation | Baseline | Hints: pain, headache |
| --- | --- | --- |
| Word edits across 198 reference words | 24 | 20 |
| Clips preserving the literal word pain, out of 14 mentions | 4 | 10 |
| False pain insertion among 18 non-pain clips | 0 | 0 |

Pain mentions include negated, historical, quoted and another-person sentences. The literal-word count is NOT affirmative-symptom recall or emergency detection. Zero insertions on 18 clips is weak evidence, not proof of no false alarms.

Known remaining errors: `back` -> `bat`; other-person pain still missing; some noisy pain mentions missing; noisy `not worried` becomes unrelated text. Therefore the hints are NOT promoted to the production adapter. Do not make an alarm from a similar-sounding word or repair pen/been/paint into pain in postprocessing.

## Reproduce

Use the separate optional cactus-compute environment, not the app requirements. Set CACTUS_TELEMETRY=0 and ASR_MODEL_PATH to a model outside Git. English PCM16/mono/16kHz WAV input is required.

```sh
python tools/try_asr.py /local/consented.wav --keywords pain headache
python tools/try_asr.py /local/consented.wav --metrics-only
python tools/benchmark_asr_runtime.py /local/consented.wav --repeats 20 --keywords pain headache --output /local/runtime-report.json
```

First command deliberately prints a transcript to the terminal for explicit local experimentation. Do not save real hypotheses, human reference transcripts or identifiable filenames in Git. All audio, including synthetic fixtures, stays outside the repository. No recordings were uploaded.

## Next steps with Prinshu

1. Confirm his evaluator's API/schema in a read-only review of his branch when available. No Prinshu branch was present at the start of this work.
2. Feed identical raw hypotheses and references to his evaluator locally; do not change its scoring or test fixtures from this branch.
3. Collect consented natural English with pain/pen and negation minimal pairs, including unseen speakers. Keep the proposed holdout sealed.
4. Compare baseline/hints on that set, including missing predictions and false term insertion. Add no more hints just to fit the known scripts.
5. Promote a candidate only after agreed review. If errors remain material, benchmark another local model on the same frozen evaluation rather than assume fine-tuning will fix them.

No safety severity rules, thresholds or clinical claims were introduced. Debangshu retains live integration and concern-level decisions.


## Critical stress audit — 13 December 2026

This increment was tested offline, not through a live phone-to-Shruti connection. Existing safety/voice/API regressions were run unchanged. Prinshu's intent/evaluator files were not edited.

### Confirmed defects fixed

- WAV validation trusted declared frame counts. Both the tool and adapter now verify complete PCM frames in bounded chunks before model loading; truncated files abstain/reject cleanly.
- Direct tool callers could bypass volunteer-path exclusion with a symlink. Resolve the real path before checking path components.
- The experiment coerced a non-string model result into apparent transcript text. Non-string, blank and oversized results now abstain. The adapter also caps text at 4000 characters without truncation, so a risk sentence is never silently cut away.
- Experiment CLI accepted NaN/infinite timeouts and leaked traceback details for bad input. Validate finite positive budgets and reject invalid WAVs with a controlled error.
- Runtime benchmarks could exit successfully despite a per-call model error. They now return failure for such runs.
- Experiment process-start failure now closes both pipe ends.

Additional regression cases cover these paths, preservation of raw negated hypotheses and failure-status reporting. Selected suite: 159 passed; one pre-existing Starlette/httpx deprecation warning. Runtime defaults remain baseline English with no keyword hints, ASR disabled unless explicitly enabled.

### Expanded development experiment

160 synthetic clips = 40 scripts x 2 macOS en-IN voices (Aman, Tara) x 2 conditions (quiet and simulated 10 dB low-pass noise). All three configurations used identical clips. These are short development clips, not 15–25-second natural user narratives, a held-out evaluation, or medical validation. Most new scripts are different from the prior experiment, but this is not claimed to be an independent test set. Audio/references remain local and outside Git. The summary file contains counts/case IDs, not audio or human transcripts.

| Metric | Baseline | Hints: pain/headache | 16-term hints |
| --- | --- | --- | --- |
| WER across 1036 reference words | 8.59% | 7.92% | 5.98% |
| Exact normalised clips / 160 | 104 | 108 | 122 |
| pain literal mentions recovered / 16 | 6 | 12 | 12 |
| cope literal mentions recovered / 12 | 9 | 9 | 12 |
| bleeding literal mentions recovered / 8 | 0 | 0 | 4 |
| dizzy literal mentions recovered / 8 | 0 | 0 | 5 |
| stitches literal mentions recovered / 8 | 6 | 6 | 8 |

The broad list was fixed before decoding: pain, headache, dizzy, bleeding, breathing, tired, exhausted, sleep, worried, anxious, cope, overwhelmed, alone, feeding, hopeless, stitches. It is experimental vocabulary, not a list of emergency triggers. The model sometimes confused bleeding with feeding/reading/pleading and pain with been/fain/praying. One broad-hint output falsely inserted feeding. No pain insertion was observed on 144 non-pain clips, which is only a finite synthetic observation.

No reference negator token was lost in 44 negated cases under the stated normalisation. This is NOT proof of preserved meaning: a sentence can keep 'not' while losing the symptom, speaker or time context. Prinshu's evaluator should measure complete minimal-pair meaning separately. Normalisation lowercased and removed punctuation and treated cannot/can't as can not, preserving the negator.

Seven synthetic nonspeech controls were tested with baseline and broad hints. Both returned text on two controls: modulated tone and varying tones. The output was unrelated short text, not a demonstrated risk phrase. We did NOT add a dictionary hack to suppress those exact strings. This is an integration blocker to review: model text alone does not establish real speech or user intent. A calibrated voice-activity/quality check and real noisy-speech evaluation are needed before changing runtime acceptance. Any proposed rejection policy must be checked for lost quiet speech and agreed with Debangshu; no live safety/voice wiring was changed.

### Additional vocabulary to evaluate

Recognition targets already exercised: pain/painful, headache, dizzy, bleeding, breathing, tired/exhausted, sleep/sleeping, worried/anxious, cope/overwhelmed, alone, feeding, hopeless and stitches. Benign controls include pen, pan, plane, paint, coat, soap, bags and ordinary activities.

Next candidates, not yet measured here: soreness, numbness, faint/fainting, fever, chest, blurred vision, latch, appetite, panic and the existing gate's approved English risk phrases. Include symptom denial, past symptoms, another person's symptoms and quoted questions for every group. Do not use a candidate term to introduce a new severity rule.

### Data expansion and the 98–99% goal

First define the target: overall WER, literal critical-term recall, phrase/negation meaning, topic accuracy and unchanged-gate outcomes are different measurements. Current pain recall of 12/16 and bleeding recall of 4/8 plainly do not support a 98–99% claim.

Practical next collection: 160 development clips (20 prompts x 4 consenting speakers x 2 conditions), plus 40 held-out clips (10 NEW prompts x 2 NEW speakers x 2 conditions). At 20 seconds per clip, 200 clips require about 67 minutes of recorded speech, plus recording/annotation overhead. Use consenting people describing invented scenarios, not actual patient history. Keep WAVs, human references and consent records outside Git and never reuse data/voice/. Use generic IDs. Capture quiet/fan/distance/device variation; note age/accent/device diversity without publishing identities.

Two people should independently check important reference wording, particularly not/cannot, speaker and timing. Freeze the holdout before decoding/tuning. Do not put transformed copies of the same speech into both splits. Synthetic augmentation is useful for testing robustness but does not add independent speakers or justify a 99% claim.

For scale: with ZERO misses in 299 independent relevant cases, the exact one-sided 95% lower confidence bound on recall is about 99%. This is an illustrative binomial calculation, not a medical release rule; repeated words from one speaker/recording are not independent. Observing some misses requires more evidence. Finite test success cannot guarantee emergency detection. Method reference: https://www.itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbici.htm

A relevant external English evaluation is AI4Bharat Svarah: 9.6 hours, 117 speakers, 65 districts/19 states, CC BY 4.0 per its current card. It is gated and needs access-condition review; none was downloaded. Use it as a separate benchmark after checking access, attribution and model-training overlap, not as a replacement for domain speech. Source: https://huggingface.co/datasets/ai4bharat/Svarah

If the frozen natural-speech results remain poor, benchmark a stronger local English recogniser before fine-tuning. Any training needs separate, rights-cleared training/development/held-out speakers. Do not train on the evaluation benchmark or label hinted predictions as ground truth. Existing lightweight Shruti hints help some terms but do not solve the known misses.

## Runtime interface and Prinshu review — recognition v2

Shruti remains the primary local recognizer. No alternative recognizer or new model dependency is shipped. Model size is a deployment advantage, not evidence of word accuracy. Experimental keyword hints remain confined to the local experiment tool; the runtime does not repair hypotheses into symptom words.

### Additive result contract

`transcribe(wav_path, language='en')` still returns transient text or None, so existing callers remain compatible. New optional `transcribe_detailed(...)` returns exactly `status`, `reason`, and `text`:

- recognized: reason None and raw trimmed text.
- abstained: reason no_text and text None. This means no usable decoder output; it does NOT establish silence.
- failed: text None and a fixed reason: disabled, unsupported_language, invalid_audio, excluded_audio, model_unavailable, busy, timeout, decoder_error, invalid_output, worker_unavailable, or runtime_error.

No exceptions, audio paths or transcripts are logged by this interface. Prinshu can adopt the optional interface in a future evaluator revision; his current evaluator still uses the compatible text/None wrapper and therefore still cannot distinguish those failure causes. This does not change the public /voice response or wire ASR into the app.

Workers now reload when the model file is replaced at the same path, and an idle worker is released when ASR is disabled. Disabling does not interrupt an in-flight request. Actual spawned-process tests cover a hung worker and a crashed worker, bounded cleanup and successful subsequent recovery. Failure responses reset the worker instead of reusing a potentially broken decoder.

Validation: 181 selected runtime, intent, safety, voice-adapter, voice-view and API tests passed, with one existing Starlette/httpx deprecation warning. A real local Shruti inference on a synthetic normal-rate English clip returned recognized through the new interface. No human audio was used. These are correctness checks, not an ASR accuracy claim.

### Read-only review of draft PR 7

Reviewed `prinshu/shruti-evaluation` at 0eea5e86843485775663f31cba504f7437cefcc0, against frozen mayank/shruti. Reproduced all 83 focused tests. The same 83 passed in a separate temporary compatibility copy with only our transcriber replaced. No Prinshu files were changed, and nothing was merged.

Confirmed issues for Prinshu:

1. `backend/asr/intent.py:44`: other-speaker filtering applies to any earlier mention in the clause. `My baby is making me anxious` and `They told me I have pain` return neutral, losing the current speaker's concern.
2. `backend/asr/intent.py:32`: deleting every double-quoted span drops self-description too. `I feel "overwhelmed" today` returns neutral.
3. `backend/asr/intent.py:41`: skipping entire past-marked clauses drops current worsening. `I had pain yesterday which is worse today` returns neutral.
4. `tools/evaluate_asr.py:14`: cannot/can't normalize together, but can not does not. The meaning check rejects `I can not cope` when required wording is `cannot cope`, despite equivalent negation. Topic matching also needs a regression for this form.

These findings concern topic selection and evaluation normalization. They do not demonstrate a safety-gate downgrade: the existing gate remains separate and runs first. Keep severity ownership unchanged. Proposed regressions should include both true other-speaker quotations and first-person feelings with quoted words, both resolved past symptoms and current worsening, and all three negated cope forms.

PR: https://github.com/dab1704/LITTLEMOMENTS_CODERED/pull/7

### Cached-output scoring, not human validation

Prinshu's unchanged evaluator was additionally run locally against cached outputs from the existing 160 synthetic development clips. Under his normalization, baseline Shruti WER was 8.62%, with 102/136 literal critical-term references recognized; the fixed experimental broad hints produced WER 6.01%, 124/136 recognized and one false critical-term insertion. These differ slightly from earlier one-off WER normalization and must not be mixed. No meaning annotations were supplied for this replay, so it establishes no meaning-preservation accuracy. No files containing audio paths or reference/hypothesis text are committed.

This is still inadequate evidence for 98–99% real-world recognition. The next accuracy decision needs frozen, independently annotated natural-speech cases from unseen consenting speakers. More synthetic voices are diagnostics, not independent human validation.

## Integration hardening and longer synthetic clips

A worker response claiming recognition while carrying a failure reason, empty text, or no text is now rejected as invalid output. It cannot become accepted text or be confused with a legitimate decoder abstention. The existing text/None interface and default decoder remain unchanged. Regression suite: 184 passed (one existing deprecation warning).

An additional exploratory test joined 40 previously used Rishi synthetic utterances into eight longer quiet clips (five utterances each, separated by quarter-second silence). This is one synthetic voice, reused development material, and artificial concatenation, not a natural conversation or independent holdout. Using the unchanged Prinshu evaluator: baseline made 7 edits across 258 reference words and recognized 19/20 annotated critical term occurrences as counted per clip; fixed broad hints made 7 edits, recognized 20/20, and produced one false critical-term insertion. The latter count is distinct phrase presence per clip, not necessarily every spoken occurrence. These observations do not establish real-world accuracy or justify enabling hints by default. No audio or references were committed.

Live /voice integration and safety ordering remain Debangshu's responsibility under the handoff. This branch changes only the isolated adapter, its tests and owned documentation.

## Supplied human voice-note evaluation

Eleven user-supplied human-recorded voice notes were converted locally to mono PCM16 16 kHz WAV for an offline experiment. No original audio, converted audio, transcript, model weights, identifying paths or per-clip text are committed. All eleven produced nonempty baseline output. Ten are short scripted app lines; they are not an independent benchmark of the symptom vocabulary. A second recognizer was used only as a provisional comparison, not as ground truth. Without human reference transcripts for those ten clips, their recognition accuracy is unknown.

The user provided an approximate handwritten reference for the longest clip and later confirmed one omitted phrase, which was added to the local reference. Against that 142-word approximate reference, the baseline whole-clip output had 48 word edits (33.8% WER). Slowing the audio to 90% and using fixed 15-second chunks had 33 edits (23.2% WER); one trial with pause-based splitting scored 32 edits (22.5%) but lost an important word relating to the speaker's sense of self. Audio speed and chunk boundaries were selected using this same recording, so these numbers are development results, not held-out performance. Approximate reference wording, spelling and contraction normalization affect the score. WER is not a measure of safety or meaning preservation.

On the ten shorter notes, slowing audio changed comparison-model disagreement by zero edits in nine cases and by one additional edit in one case. Neither the other model nor this small, correlated sample can establish real-world accuracy. No audio preprocessing, chunking or keyword hints were added to the runtime as a result; the best settings require independent human-verified test recordings, especially negations and symptom terms. No model training occurred. The ASR component is still opt-in and is not wired to the live voice endpoint; that integration and safety ordering remain with Debangshu.

Local model: Shruti `.cact`, approximately 29.5 MB (bytes), kept outside Git and configured via `ASR_MODEL_PATH`. See the earlier setup and environment sections for installation. Temporary experiment files under the system temporary directory may be removed by the OS; they are not a durable shared dataset. The original supplied recordings remain in their existing local location.
