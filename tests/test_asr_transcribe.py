"""Mayank-owned runtime tests. Synthetic bytes and fakes; no model dependency."""
import importlib
import json
import time
import wave

import pytest

from tools.try_asr import validate_keywords, validate_wav
from tools.benchmark_asr_runtime import summarise

asr = importlib.import_module('backend.asr.transcribe')


def make_wav(path, *, channels=1, rate=16000, width=2, frames=160):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as handle:
        handle.setparams((channels, width, rate, frames, 'NONE', 'not compressed'))
        handle.writeframes(b'\0' * frames * channels * width)
    return path


@pytest.mark.parametrize('options', [{'frames': 0}, {'channels': 2}, {'rate': 48000}, {'width': 1}])
def test_reject_invalid_benchmark_wav(tmp_path, options):
    with pytest.raises(ValueError):
        validate_wav(make_wav(tmp_path/'bad.wav', **options))


def test_reject_volunteer_recordings(tmp_path, monkeypatch):
    path = make_wav(tmp_path/'data'/'voice'/'private.wav')
    with pytest.raises(ValueError):
        validate_wav(path)
    monkeypatch.setenv('ASR_ENABLED', '1')
    monkeypatch.setattr(asr, '_Runtime', lambda _: pytest.fail('Model must not load'))
    assert asr.transcribe(path) is None


def test_valid_synthetic_wav(tmp_path):
    assert validate_wav(make_wav(tmp_path/'ok.wav')) == .01


@pytest.mark.parametrize('hints', [['pain']*17, ['https://example.com'], [''], ['pain\nheadache'], ['a'*49], ['123']])
def test_bad_hints_rejected(hints):
    with pytest.raises(ValueError):
        validate_keywords(hints)


def test_hints_bounded_normalised_and_deduplicated():
    assert validate_keywords([' Pain ', 'pain', 'headache', 'cannot cope']) == ['pain', 'headache', 'cannot cope']
    assert validate_keywords([]) == []


def test_summary_omits_hypotheses_and_paths_and_reports_incomplete_runs():
    rows = [{'text': 'sensitive example', 'file': 'private.wav', 'heard': True,
             'inference_s': .2, 'load_s': .1, 'process_peak_rss_mb': 100},
            {'heard': False, 'error': 'RuntimeError', 'load_s': .1}]
    result = summarise(rows, 4)
    assert result['completed_calls'] == 2
    assert result['uncompleted_calls'] == 2
    assert result['timed_calls'] == 1
    assert result['error_calls'] == 1
    assert result['p95_sample_warning']
    assert 'sensitive' not in json.dumps(result) and 'private.wav' not in json.dumps(result)
    assert summarise([], 3)['uncompleted_calls'] == 3


def test_summary_nearest_rank_p95():
    rows = [{'heard': True, 'inference_s': i/100, 'load_s': .1} for i in range(1, 21)]
    result = summarise(rows, 20)
    assert result['p95_inference_s'] == .19
    assert not result['p95_sample_warning']


class FakePipe:
    closed = False
    def poll(self, timeout):
        self.wait = timeout
        return False
    def close(self):
        self.closed = True


class FakeProcess:
    def __init__(self, fail=False):
        self.alive = False
        self.fail = fail
        self.terminated = False
    def start(self):
        if self.fail:
            raise OSError('cannot spawn')
        self.alive = True
    def is_alive(self):
        return self.alive
    def terminate(self):
        self.terminated = True
        self.alive = False
    def join(self, timeout):
        pass


class FakeContext:
    def __init__(self, fail=False):
        self.parent, self.child = FakePipe(), FakePipe()
        self.process = FakeProcess(fail)
    def Pipe(self):
        return self.parent, self.child
    def Process(self, **kwargs):
        return self.process


def test_runtime_times_out_and_closes_native_process(monkeypatch):
    context = FakeContext()
    monkeypatch.setattr(asr.mp, 'get_context', lambda _: context)
    runtime = asr._Runtime('fake-model')
    with pytest.raises(TimeoutError):
        runtime.run('fake.wav', time.monotonic()+.02)
    assert 0 < context.parent.wait <= .02
    runtime.close()
    assert context.process.terminated and context.parent.closed and context.child.closed


def test_spawn_failure_closes_both_pipe_ends(monkeypatch):
    context = FakeContext(fail=True)
    monkeypatch.setattr(asr.mp, 'get_context', lambda _: context)
    with pytest.raises(OSError):
        asr._Runtime('fake-model')
    assert context.parent.closed and context.child.closed


@pytest.mark.parametrize('keywords', [None, ['pain', 'headache']])
def test_experiment_passes_hints_without_rewriting_hypothesis(monkeypatch, keywords):
    import sys
    from types import SimpleNamespace
    from tools.try_asr import worker
    calls = []
    class Model:
        def __init__(self, path):
            pass
        def transcribe(self, path, **options):
            calls.append(options)
            return {'text': 'i hold a pen'}
    class Pipe:
        def __init__(self):
            self.commands = iter(['synthetic.wav', None])
            self.messages = []
            self.closed = False
        def send(self, message):
            self.messages.append(message)
        def recv(self):
            return next(self.commands)
        def close(self):
            self.closed = True
    monkeypatch.setitem(sys.modules, 'cactus', SimpleNamespace(Whistle=Model, set_threads=lambda _: None))
    pipe = Pipe()
    worker(pipe, 'fake-model', keywords)
    assert calls == [{'language': 'en', 'keywords': keywords or None}]
    assert pipe.messages[1]['text'] == 'i hold a pen'
    assert pipe.closed


@pytest.mark.parametrize('value', ['pain', [None], [4]])
def test_hint_api_rejects_wrong_types(value):
    with pytest.raises(ValueError):
        validate_keywords(value)
