# Two-person Shruti accuracy plan

## Constraint

Recognising a word and deciding clinical severity are separate tasks. `pain` is an important recognition target, not an automatic emergency label. Severity stays with Debangshu's existing gate and reviewed policies. We cannot promise no missed emergencies: the gate cannot match a phrase the recogniser omitted.

## Owners and branches

| Workstream | Owner | Branch | Files |
|---|---|---|---|
| ASR reliability, decoding and performance | Mayank | mayank/shruti-recognition | backend/asr/transcribe.py, tools/try_asr.py; new tools/benchmark_asr_runtime.py, tests/test_asr_transcribe.py, docs/ASR_RECOGNITION.md |
| Evaluator, context and regression dataset | Prinshu | prinshu/shruti-evaluation | backend/asr/intent.py; new evaluator, synthetic fixtures, semantic/evaluation/safety-boundary tests and evaluation notes listed in his handoff |
| Gate, alert policy, approved copy, route/database integration | Debangshu, with Shreyas review | Owner-selected integration branch | No changes by either workstream |

Both workstreams start at published commit 8a594dac23bd66c394088b16e8cef7de9dbb0b5b. Keep baseline tests/test_asr_intent.py and replies.py frozen to avoid conflicts. Use new test files. No frontend work in this sprint. The current planning branch changes documentation only and is not an integration branch.

## Sequence

1. Freeze baseline: model checksum, runtime version, forced English, two CPU threads, current timeout, current 122-test selected suite. All human audio stays local with consent; never reuse data/voice/.
2. Prinshu builds the model-free evaluator first while Mayank benchmarks the current recogniser and its silence/timeout/recovery paths. Agree metric JSON schema before comparing candidates.
3. Create minimal pairs before adding decoder hints. Include pain/pen/pan, no pain/current pain, can/cannot cope, worry/not worried, current/past/quoted/another-person symptoms. Add existing safety examples read-only; new severity expectations require owner review.
4. Run an initial 30-clip synthetic smoke test (ten small groups, three conditions) to debug the pipeline. Do not call this human accuracy. Keep some phrases frozen from the start.
5. Collect a consented human evaluation when available: proposed 80 development clips (20 scripts x 2 speakers x 2 conditions), then 40 frozen clips using 20 NEW scripts x a third speaker x 2 conditions. This is 120 clips, about 40 minutes of raw speech at 20 seconds each, plus setup and annotation. With only two speakers, explicitly report that the holdout is not speaker-independent. Clinical validation is out of scope.
6. Mayank compares one change at a time: baseline; a short domain keyword-hint list; then any separately justified input normalisation. Raw English is the control. Do not apply our heavily isolated Maya OUTPUT recordings pipeline to mothers' INPUT clips by default: suppression can remove weak syllables. Compare raw and processed input if testing it.
7. Prinshu scores every candidate on the SAME manifest, including abstentions, and audits meaning-changing errors. Development tuning must not inspect holdout transcripts repeatedly. Unseal the holdout once for a selected candidate; retire it as a holdout if tuned against it.
8. Review results together and submit separate draft PRs. Debangshu integrates and runs gate/voice/API regressions plus real phone/server tests. New reply sentences need review before use. No direct main pushes or merges.

## Metrics, with honest limits

- Overall WER plus exact transcript count.
- Recognition recall of annotated critical terms/phrases, with misses AND abstentions.
- False critical-term insertion rate on benign controls.
- Negation/meaning-preservation errors, not only spelling errors.
- Topic confusion matrix and per-topic precision/recall; neutral fallback and unknown topics counted.
- Existing-gate outcomes on reference versus ASR transcript, measured separately. A discrepancy is an ASR/coverage finding, not permission to change the gate.
- Model load time, inference median and p95, full upload-to-reply latency separately, RSS and timeouts/recovery. Report sample size: p95 from three runs is not useful.

Do not pick a medically meaningful release threshold ourselves. Demo blockers: any regression on the existing safety suite; an introduced negation reversal or invented risk phrase in the frozen critical examples; lowering/closing concern; hangs beyond the deadline; audio/transcript persistence contrary to the handoff. Passing those finite examples is not a clinical safety guarantee. A recall target requires a denominator, enough samples and owner approval.

## Training decision

Keyword hints are not fine-tuning. Test them first: recovering `pain` is not a win if `pen` becomes `pain`. Do not add an auto-correction dictionary that turns similar words into alarm words.

If clean, natural human English still performs poorly, compare a larger local ASR model on the identical holdout and available CPU/memory before training. Fine-tuning needs rights-cleared training speech, separate speakers/phrases for evaluation, reproducible model versions and a measured improvement that survives the holdout. The current ten synthetic cases cannot justify training or a claim of improved human accuracy.

## Questions for the integration owner

Which English clinical phrases and severity expectations are already approved? Are physical-symptom emergencies in the current gate's scope? What response field or banner routes the phone to Help for text-triggered REFER/EMERGENCY? Where will the combined voice-plus-text concern be computed? What is the target host's actual memory/CPU budget? No contributor should infer these answers from keyword lists.

## References

- Shruti model card: https://huggingface.co/udgamlabs/Shruti — supported keyword hints, English forcing and limitations. Existing smoke observations are documented separately in SHRUTI_RESEARCH_AND_HANDOFF.md.
- CDC maternal warning signs: https://www.cdc.gov/hearher/maternal-warning-signs/index.html — illustrates why symptom context and severity matter; it is not a replacement triage policy for this app or a change to India's care pathway.
