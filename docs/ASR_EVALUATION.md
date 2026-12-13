# Shruti offline evaluation

This is an experimental, English-only evaluator, not a clinical validation or a safety gate. It never uploads audio. Run it locally with explicit permission and do not commit manifests, human references, audio, models, results containing identifiers, or recordings. Keep all audio outside any data/voice directory. Use generic, non-identifying case IDs and speaker IDs. Synthetic text fixtures are not a measure of real-world accuracy.

## Local manifest

Store the JSON manifest outside Git and keep it private. Relative WAV paths are relative to the manifest. Every case has a unique case_id, source ("synthetic" or "consented"), generic speaker_id, condition, wav_path, reference, and split ("development" or "holdout"). Optional arrays critical_terms, meaning_required, and meaning_forbidden contain exact phrases reviewed for that case. An empty reference is permitted for silence/noise. Paths under data/voice are refused, including resolved symlinks. IDs and the same audio hash cannot cross splits. Each file is read locally to calculate SHA-256. Hashes are not printed.

Example structure (replace all placeholders locally; do not commit actual paths or text):

    {"cases": [{"case_id": "dev_001", "source": "synthetic",
      "speaker_id": "speaker_01", "condition": "quiet",
      "wav_path": "local.wav", "reference": "I have pain",
      "critical_terms": ["pain", "no pain"],
      "meaning_required": ["have pain"], "meaning_forbidden": ["no pain"],
      "split": "development"}]}

The recognizer is the existing public transcribe(path, language="en") adapter. It is disabled by default and requires an independently obtained local runtime and model. Set ASR_ENABLED=1, ASR_MODEL_PATH and CACTUS_TELEMETRY=0 using the team's documented local setup. Do not install or download a model solely to run model-free tests.

    python tools/evaluate_asr.py path/to/local_manifest.json --model shruti-version --runtime cactus-version --decode "english two threads"

The report includes only aggregate metrics, non-identifying case IDs, outcomes and supplied model/runtime/decode identifiers, never references, hypotheses, paths, audio hashes or exception messages. Do not include names, local paths or other private information in the metadata or IDs. Avoid redirecting console output to a shared location. No recognizer exceptions are printed. The adapter returns None for silence, timeout and failures, so these are reported as abstentions; exceptions escaping the adapter are failures. The evaluator cannot distinguish adapter timeout from other None outcomes without a future public interface change.

## Metrics and limits

Tokenization case-folds, normalizes curly apostrophes, expands selected contractions, normalizes can not and cannot to cannot, and retains alphanumeric tokens; punctuation is removed. It preserves negation, speaker and time words. WER is total Levenshtein word edits divided by total reference words within each split. An empty reference has undefined per-case WER and its hypothesized words are reported separately as empty-reference insertions. The aggregate edit total includes those insertions, while the denominator remains all reference words; if the total denominator is zero WER is null.

Critical phrase recall counts case/phrase occurrences present in each reference and checks exact contiguous tokens in the hypothesis. False insertions count annotated phrases absent from the reference but present in the hypothesis; this is not a general hallucination rate. All cases, including abstentions and failures, remain in the reference and critical-recall denominators. Missed phrase counts are broken down by recognized output, abstention, and failure; each case also reports its number of misses without disclosing the phrases.

Meaning checks are explicit, case-specific required and forbidden phrases. A recognized output passes only if every required phrase appears and no forbidden phrase does. A forbidden phrase is separately counted as a reversal. These are narrow tests, not general semantic understanding: reviewers must choose contrast phrases that do not overlap incorrectly and must annotate speaker, time and negation in each test. Missing outputs fail meaning checks, but are not counted as reversals. No severity is computed.

Reports separate development and holdout splits, include case counts and case-level status/edits. Keep a holdout frozen and separate from tuning. Duplicate hashes across splits are rejected; the tool does not guarantee speaker independence. Report the sample sizes and conditions, and never present a synthetic result as user or clinical accuracy.

## Run tests

    python -m pytest tests/test_asr_evaluation.py tests/test_asr_semantics.py tests/test_asr_safety_boundary.py tests/test_asr_intent.py

The topic matcher is a limited deterministic heuristic, not triage. Its context rules do not change the safety gate, which the integration owner must run first on the complete unmodified transcript. Negation, quotations, other speakers and time remain difficult; tests are not a proof of coverage. Physical-symptom escalation and any gate mismatch require the safety owner's review.
