# Prinshu / Codex handoff: Shruti evaluation and meaning

## Start here

We are building an English-only, offline speech-to-text feature for LittleMoments. Mayank owns recognition/runtime improvements. You own evaluation and deterministic topic context. Debangshu owns all safety decisions, live route/database wiring and final integration. This is screening support; there is no free-form medical chatbot.

Repository: https://github.com/dab1704/LITTLEMOMENTS_CODERED
Frozen shared base: `8a594dac23bd66c394088b16e8cef7de9dbb0b5b` on `mayank/shruti`.

Start from a clean checkout, not another person's dirty working directory:

```sh
git fetch origin
git switch -c prinshu/shruti-evaluation 8a594dac23bd66c394088b16e8cef7de9dbb0b5b
```

Read `docs/SHRUTI_RESEARCH_AND_HANDOFF.md`, project instructions and the existing ASR modules first. Keep this base frozen while both contributors work; do not pull main into the feature halfway through an experiment. If that branch name already exists, inspect it rather than reset it.

## Your files ONLY

May edit:
- `backend/asr/intent.py`
- NEW `tools/evaluate_asr.py`
- NEW `tests/test_asr_semantics.py`
- NEW `tests/test_asr_evaluation.py`
- NEW `tests/test_asr_safety_boundary.py`
- NEW `tests/fixtures/asr_evaluation_cases.json` — invented text only
- NEW `docs/ASR_EVALUATION.md`

Mayank owns `backend/asr/transcribe.py`, `tools/try_asr.py`, runtime tests, and keyword-hint experiments. Do not edit them. Import the public `transcribe(path, language='en')` interface.

Do not edit existing `tests/test_asr_intent.py` (mixed baseline tests), replies.py, frontend, requirements, backend/main.py, voice_adapter.py, backend/safety/, backend/voice/v2/, frontend/config.js, databases or data/voice/. If a change outside your ownership seems necessary, document it for the owner rather than making it. No severity mapping is owned by this task.

## First deliverable: model-free evaluation harness

1. Implement pure functions for normalised WER, critical-term/phrase recall, false term insertion, and meaning preservation on minimal pairs. Preserve negation in scoring; do not normalise away `not`, `never`, speaker, time or contrasts. Document tokenisation and denominator conventions. Score empty references sensibly: separately report insertions instead of dividing by zero.
2. Distinguish missed critical references from ASR abstention. An abstention is not a correct recognition. Report both counts. Missing/failed outputs stay in the denominator.
3. Add explicit detection of meaning reversals: e.g. `I have pain` / `I have no pain`; `I can cope` / `I cannot cope`; `I am not worried` / `I am worried`. Report these separately from overall WER.
4. Support a local manifest outside Git: case_id, synthetic/consented source, generic speaker_id, condition, local WAV path and reference text. Consent and references for human recordings remain local. Refuse paths inside data/voice/. Never upload audio.
5. Default report contains aggregate metrics and case IDs, NOT human transcripts, local paths, names or recordings. Do not log a recogniser exception containing user data. Synthetic text fixtures are safe to commit.
6. Keep development and frozen holdout results separate. Report sample counts, model/runtime/version and decode settings. Reject duplicate cases/audio hashes crossing the split. This is not a clinical accuracy claim.

## Second deliverable: topic context

Extend the simple topic matcher cautiously. Add tests before rules for contractions, negation scope, contrasts, past/current symptoms, another person's symptoms and quoted speech. Define desired TOPIC behaviour in the fixture, not a new emergency policy.

Important vocabulary to evaluate, not automatically escalate: pain, painful, headache, stitches, exhausted, worried, overwhelmed and the existing gate's English risk phrases. Use pain/pen/pan/plane and other benign look-alikes as negative controls. Never rewrite `pen` into `pain` after ASR. Never use fuzzy matching, hints or keyword occurrence to invent an emergency. The full unmodified transcript must go to the existing safety gate first.

For safety-boundary tests, call the existing gate read-only with its existing English fixtures and assert current behaviour is unchanged. Expected severity must come from existing tests or explicit Debangshu review. New physical-symptom triage requirements go into a `needs_owner_review` list, not hardcoded expected EMERGENCY values. A positive transcript must not lower an existing concern. Use existing combine(), never a competing severity function. Any mismatch with the gate is reported, not patched in the gate.

## Tests to include

- Perfect transcript; substitutions/deletions/insertions; empty reference and hypothesis; punctuation/case handling; missing predictions; timeout; invalid manifest; duplicate split IDs/hashes.
- Critical words present/missed; harmless false insertion; negation reversal; correct word in wrong speaker/time context.
- Empty/gibberish/long input; multiple topics; positive words alongside a concern.
- Safety-level invariance for ROUTINE, MONITOR, REFER and EMERGENCY. REFER/EMERGENCY must not select a cheerful reply.
- Silence, synthetic noise, short clips and overlapping synthetic voices in local audio evaluation. No audio in Git, including synthetic audio.

Run your model-free tests plus baseline ASR and existing safety/voice/API regressions. Do not fabricate model test results if the model is unavailable. Send Mayank: changed filenames, test command/count, aggregate report, difficult case IDs, and open questions.

## Git and review

Only add files by exact name. Never `git add .`. Never commit audio/model weights, .env, keys, *.db, *.pyc, human references/transcripts or volunteer data. Push only your `prinshu/shruti-evaluation` branch. Open a draft PR for review; do not merge to main or modify Mayank's branch. Debangshu decides the final integration target.

Do not run training or install cloud transcription services. First build the evaluator so Mayank can compare baseline and candidate honestly. Suggested order: evaluator tests -> text fixtures -> topic-context tests -> optional local model run -> report and draft PR.
