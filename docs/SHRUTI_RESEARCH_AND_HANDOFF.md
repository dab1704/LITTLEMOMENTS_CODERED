# Shruti feature: research, experiment and integration handoff

Date: 13 December 2026. Branch: `mayank/shruti`, based on `origin/main` at `198f966`.
Status: standalone ASR and topic/reply modules implemented; not connected to `/voice`.
No existing backend implementation, frontend, config, safety, voice-v2, database or real recording was changed.

## What the feature means

The existing voice features describe how a clip sounds relative to the mother's baseline. This addition turns speech into transient English text so the existing safety gate can inspect it, then selects a fixed reply for a topic. This is screening support, not an unrestricted voice chatbot. Transcription itself must happen before text exists; the safety gate is the first decision on that text, before topic classification or reply selection.

Implemented new files:
- `tools/try_asr.py`: explicit local experiment; validates WAV input and prints the transcript to the terminal. It does not save transcripts. Do not redirect real transcripts into reports or Git.
- `backend/asr/transcribe.py`: opt-in `transcribe(path, language='en') -> str | None`, lazy model, two CPU threads, reused spawned worker, 20-second budget including queue wait/loading/inference, worker termination on failure/timeout, telemetry disabled.
- `backend/asr/intent.py`: deterministic English topic matching, small negation handling, bounded input, neutral/unclear fallback. Topics never determine safety or close an alert. Priority matching is a demo heuristic, not clinical triage.
- `backend/asr/replies.py`: fixed DRAFT text and reply selection. REFER/EMERGENCY selects Help copy regardless of topic. Positive text cannot select cheerful copy under MONITOR. Reply copy awaits Debangshu and Shreyas review.
- `tests/test_asr_intent.py`: synthetic examples, negation, invalid/long input, existing raise-only combination, safety-overrides-copy, disabled mode, worker reuse/reset and lock contention.

`ASR_ENABLED=0` and `STORE_TRANSCRIPT=0` are defaults. No persistence exists in this module: the latter flag is only exposed for the integration owner. Do not activate transcript storage without first resolving the recorded privacy wording. The model path must be supplied by `ASR_MODEL_PATH` and must stay outside Git.

## Research findings and decisions

1. The original Cactus Shruti model is 55M parameters, Apache-2.0, about 29.5 MB. Its model card publishes Svarah Indian-English WER around 22.5%, which is not 77.5% sentence or intent accuracy. It recommends forcing English for all-English Indian-accented speech and discloses weaker English performance than larger models. Source: https://huggingface.co/udgamlabs/Shruti
2. The Python Cactus package sends anonymous usage counts by default. We set `CACTUS_TELEMETRY=0` before importing it. Source: the same model card and https://github.com/udgamlabs/shruti
3. Runtime choice matters more than download size. The ONNX documentation reports roughly 0.8–1 GB for its 4-bit build versus about 120 MB for int8, and documents Linux accuracy differences. Prefer the original engine for this experiment; benchmark the exact Linux host before choosing deployment. Source: https://raw.githubusercontent.com/udgamlabs/shruti/main/onnx/docs/limits.md
4. Render Free provides 0.1 CPU and 512 MB. The larger ONNX footprint exceeds that RAM before the web app is included. Our smaller local engine measurement does not establish Render latency or combined app memory. Laptop demo first; ASR off remains the fallback. Source: https://render.com/docs/compute-plans
5. Microsoft HAX recommends communicating capability limits and providing efficient recovery. Our implication: explicit recording, processing and reply states; a mute/replay control; no claim of continuous listening or guaranteed understanding. Source: https://www.microsoft.com/en-us/haxtoolkit/ai-guidelines/
6. Google's archived conversation-design guidance separates no-input from no-match and avoids endless reprompts. Use finite Retry and Help exits; do not silently invent a topic. This is design guidance, not a dependency on the retired Actions platform. Source: https://developers.google.com/assistant/conversation-design/errors
7. Published ASR research demonstrates non-speech hallucination risks in Whisper. That result cannot be transferred quantitatively to Shruti; it justifies testing silence, noise and overlap rather than trusting fluent output. Source: https://doi.org/10.1145/3630106.3658996

## Local measurements: synthetic smoke test ONLY

Runtime: cactus-compute 4.3.1, downloaded Cactus engine 4.2.2; Python 3.14, macOS arm64, 2 CPU threads. The native library links libc++ and libSystem; no GPU framework is linked. Model size: 29,546,527 bytes. Model and audio remain outside the repository.

Input: macOS Aman en-IN synthetic voice, not Mayank's voice, not a real Indian-accent benchmark. Ten short cases (nine topics plus negation), plus longer speech and 20-second digital-silence/random-noise controls. The long timing clip is time-stretched synthetic speech, 19.967 seconds, not a natural human recording. Three inference repeats per clip.

- Short cases: 8/10 exact normalised transcripts; 4 edits / 90 reference words = 4.44% WER.
- Errors include `pain` -> `pen`, and `and enjoyed` -> `in enjoy`.
- Long clip: median inference 0.138 seconds over 3 runs. The synthetic reference's `words` became `births`.
- Observed model-load time about 0.044–0.063 seconds with runtime files already cached.
- Maximum observed process RSS across the batches: 146.5 MiB (includes Python/runtime; not total app memory).
- Both digital silence and this one random-noise control produced no transcript on all 3 repeats. This does not establish safety under real background noise.
- Real adapter smoke: English result, repeated-call model reuse, silence -> None, forced deadline -> worker terminated and reset.
- Selected regression suite: 122 passed, 1 existing Starlette/httpx deprecation warning.

These are smoke results. Human English accuracy, baby crying, two human voices, microphone distance and 10 human clips per intent remain untested. Do not quote the synthetic WER as user or clinical accuracy. The generic neutral fallback and keyword classifier remain limited when ASR drops critical words.

## Reproduce without changing app dependencies

Use a separate environment, install `cactus-compute==4.3.1`, and download `shruti.cact` plus `config.json` from https://huggingface.co/udgamlabs/Shruti/tree/main into a local directory outside the repository. Set `CACTUS_TELEMETRY=0` before the first runtime import. First-time engine/model download requires networking; cached inference was tested locally.

```sh
export CACTUS_TELEMETRY=0
export ASR_MODEL_PATH=/absolute/path/outside/git/shruti.cact
python tools/try_asr.py /absolute/consented-english.wav --repeats 3
```

Use PCM16, mono, 16 kHz WAV. Convert consented input locally with ffmpeg if needed. For the optional adapter, also set `ASR_ENABLED=1`. No global requirements file was edited; the experiment runtime remains separate. Models, audio, `.env`, database files and bytecode must never be staged.

## Integration owned by Debangshu: pending

- Call ASR while the temporary WAV still exists; if it fails, preserve the original voice result.
- Feed the FULL transcript to the existing gate before any length-bound topic matching. Never preprocess away a negation or risk phrase for the gate.
- Combine existing concern, voice signal and text gate using the existing raise-only rules. Only the owner defines any additional intent-to-monitoring policy; none is invented here.
- Select a reply using the combined concern, not a transcript-only level. Persist allowed metadata only, not transcript text by default. Delete server audio after all required analyses; the handoff's phrase “right after transcription” must not cause deletion before existing voice analysis completes.
- Extend `/voice` with heard/intent/reply_key. Resolve how EMERGENCY/REFER reaches the existing phone flow: those three fields alone do not define a navigation contract. Prefer the existing safety response/banner mechanism, agreed by the owner. No inference from sentiment is sufficient.
- Human approval of the reply table is required before enabling playback. Maya stays silent while recording; stop playback before opening the microphone and when leaving the screen. Unknown reply keys must never produce an invented reply.
- Test enabled and disabled modes on the deployment host. A laptop result cannot validate Linux or a 0.1-CPU instance.
- Keep all ASR/reply changes out of main until reviewed. Existing UI work remains on mayank/next and was not copied into this branch.
