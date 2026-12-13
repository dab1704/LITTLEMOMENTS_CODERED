"""Synthetic text only. No model, audio files or DB required."""
import importlib
import threading
import wave

import pytest

from backend.asr.intent import classify
from backend.asr.replies import REPLIES, REPLY_VERSIONS, REVIEW_STATUS, TOPIC_REPLIES, reply_for
from backend.safety.rules import combine

asr = importlib.import_module('backend.asr.transcribe')


@pytest.mark.parametrize('text, expected', [
    ("I'm so tired, haven't slept", 'tired'),
    ('I have not slept', 'tired'),
    ('I keep worrying about the baby', 'worried'),
    ('I feel low', 'low_mood'),
    ('I feel sad and empty', 'low_mood'),
    ("I can't cope with everything", 'overwhelmed'),
    ('no one helps me', 'alone'),
    ('I am lonely', 'alone'),
    ('feeding is hard', 'baby_feeding'),
    ('pain, stitches, headache', 'physical'),
    ('I felt better today', 'positive'),
    ('I watched the rain', 'neutral'),
    ('I am not sad', 'neutral'),
    ("I don't feel sad", 'neutral'),
    ('I am not worried but I am tired', 'tired'),
    ('I am not sad. Feeding is hard.', 'baby_feeding'),
    ('', 'unclear'), ('   ', 'unclear'), (None, 'unclear'),
    ('123 #$% ?', 'unclear'), ('asdfghjkl', 'neutral'),
    ('tired ' * 10000, 'unclear'),
])
def test_topic_matching(text, expected):
    assert classify(text) == expected


@pytest.mark.parametrize('existing', ['ROUTINE', 'MONITOR', 'REFER', 'EMERGENCY'])
def test_fine_cannot_lower_or_close_concern(existing):
    # Only the existing rules combine levels; the classifier does not set levels.
    assert classify('I feel fine') == 'positive'
    assert combine([existing, 'ROUTINE']) == existing
    key = reply_for('positive', existing)
    assert key in REPLIES
    if existing in ('EMERGENCY', 'REFER'):
        assert key == 'reply_help'
    elif existing == 'MONITOR':
        assert key == 'reply_neutral'


@pytest.mark.parametrize('level', ['EMERGENCY', 'REFER'])
@pytest.mark.parametrize('topic', ['positive', 'neutral', 'tired', 'unclear', None])
def test_help_copy_overrides_topic(level, topic):
    assert reply_for(topic, level) == 'reply_help'


def test_unknown_reply_and_level_fail_closed():
    assert reply_for('unknown', 'ROUTINE') == 'reply_unclear'
    assert reply_for('positive', 'typo') == 'reply_unclear'
    assert REVIEW_STATUS == 'approved_by_debangshu_for_demo'


@pytest.fixture
def wav_and_model(tmp_path, monkeypatch):
    wav = tmp_path / 'synthetic.wav'
    with wave.open(str(wav), 'wb') as handle:
        handle.setparams((1, 2, 16000, 1600, 'NONE', 'not compressed'))
        handle.writeframes(b'\0\0' * 1600)
    model = tmp_path / 'fake.cact'
    model.write_bytes(b'fake')
    monkeypatch.setenv('ASR_MODEL_PATH', str(model))
    monkeypatch.setattr(asr, '_runtime', None)
    monkeypatch.setattr(asr, '_lock', threading.Lock())
    yield wav, model
    asr._reset()


def test_disabled_never_constructs_runtime(wav_and_model, monkeypatch):
    monkeypatch.delenv('ASR_ENABLED', raising=False)
    monkeypatch.setattr(asr, '_Runtime', lambda _: pytest.fail('runtime loaded while disabled'))
    assert asr.transcribe(wav_and_model[0]) is None
    assert asr._runtime is None
    monkeypatch.delenv('STORE_TRANSCRIPT', raising=False)
    assert not asr.store_transcript_enabled()
    monkeypatch.setenv('STORE_TRANSCRIPT', '1')
    assert asr.store_transcript_enabled()


def test_invalid_inputs_never_raise(wav_and_model, monkeypatch):
    monkeypatch.setenv('ASR_ENABLED', '1')
    assert asr.transcribe(None) is None
    assert asr.transcribe('/does-not-exist.wav') is None
    assert asr.transcribe(wav_and_model[0], language='hi') is None
    monkeypatch.delenv('ASR_MODEL_PATH')
    assert asr.transcribe(wav_and_model[0]) is None


def test_lazy_reuse_and_timeout_reset(wav_and_model, monkeypatch):
    monkeypatch.setenv('ASR_ENABLED', '1')
    made = []
    class FakeRuntime:
        def __init__(self, model_path):
            self.model_path = model_path
            self.closed = False
            self.timeout = False
            made.append(self)
        def run(self, path, deadline):
            if self.timeout:
                raise TimeoutError()
            return '  I feel tired  '
        def close(self):
            self.closed = True
    monkeypatch.setattr(asr, '_Runtime', FakeRuntime)
    assert asr.transcribe(wav_and_model[0]) == 'I feel tired'
    assert asr.transcribe(wav_and_model[0]) == 'I feel tired'
    assert len(made) == 1
    made[0].timeout = True
    assert asr.transcribe(wav_and_model[0]) is None
    assert made[0].closed and asr._runtime is None
    assert asr.transcribe(wav_and_model[0]) == 'I feel tired'
    assert len(made) == 2


def test_lock_contention_abstains(wav_and_model, monkeypatch):
    monkeypatch.setenv('ASR_ENABLED', '1')
    monkeypatch.setattr(asr, 'TIMEOUT_SECONDS', .01)
    asr._lock.acquire()
    try:
        assert asr.transcribe(wav_and_model[0]) is None
    finally:
        asr._lock.release()


def test_reply_versions_match_the_phone_texts_and_the_main_text_is_the_first():
    """frontend/src/locales/en.json talk.replies holds the same versions, in the same order, as arrays."""
    import json
    from pathlib import Path
    phone = json.loads((Path(__file__).parent.parent / "frontend/src/locales/en.json").read_text(encoding="utf8"))["talk"]["replies"]
    assert phone == REPLY_VERSIONS
    assert all(REPLIES[key] == versions[0] for key, versions in REPLY_VERSIONS.items())
    assert set(TOPIC_REPLIES.values()) | {"reply_help"} == set(REPLIES)      # the reply_key names did not change
    assert [len(REPLY_VERSIONS[k]) for k in ("reply_tired", "reply_worried", "reply_low_mood")] == [2, 2, 2]
