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
