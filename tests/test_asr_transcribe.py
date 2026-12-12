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


def test_truncated_wav_is_rejected_before_model_load(tmp_path, monkeypatch):
    path = make_wav(tmp_path/'truncated.wav', frames=2000)
    path.write_bytes(path.read_bytes()[:-500])
    with pytest.raises(ValueError, match='Truncated'):
        validate_wav(path)
    model = tmp_path/'fake.cact'
    model.write_bytes(b'fake')
    monkeypatch.setenv('ASR_ENABLED', '1')
    monkeypatch.setenv('ASR_MODEL_PATH', str(model))
    monkeypatch.setattr(asr, '_Runtime', lambda _: pytest.fail('Truncated input reached model'))
    assert asr.transcribe(path) is None


def test_symlink_cannot_bypass_volunteer_exclusion(tmp_path):
    original = make_wav(tmp_path/'data'/'voice'/'excluded.wav')
    link = tmp_path/'innocent.wav'
    link.symlink_to(original)
    with pytest.raises(ValueError, match='Volunteer'):
        validate_wav(link)


@pytest.mark.parametrize('timeout', [float('nan'), float('inf'), 0, -1])
def test_experiment_rejects_nonfinite_or_nonpositive_deadline(tmp_path, timeout):
    from tools.try_asr import run_experiment
    with pytest.raises(ValueError):
        list(run_experiment([make_wav(tmp_path/'ok.wav')], tmp_path/'fake', timeout))


def test_experiment_rejects_empty_input_batch():
    from tools.try_asr import run_experiment
    with pytest.raises(ValueError, match='At least one'):
        list(run_experiment([], 'unused'))


@pytest.mark.parametrize('hypothesis', [None, 12, ['pain'], ' ', 'x'*4001, 'I have no pain'])
def test_experiment_never_stringifies_or_truncates_model_output(monkeypatch, hypothesis):
    import sys
    from types import SimpleNamespace
    from tools.try_asr import worker
    class Model:
        def __init__(self, path):
            pass
        def transcribe(self, path, **options):
            return {'text': hypothesis}
    class Pipe:
        def __init__(self):
            self.commands = iter(['synthetic.wav', None])
            self.messages = []
        def send(self, message):
            self.messages.append(message)
        def recv(self):
            return next(self.commands)
        def close(self):
            pass
    monkeypatch.setitem(sys.modules, 'cactus', SimpleNamespace(Whistle=Model, set_threads=lambda _: None))
    pipe = Pipe()
    worker(pipe, 'fake')
    if hypothesis == 'I have no pain':
        assert pipe.messages[1]['text'] == hypothesis
    else:
        assert pipe.messages[1]['heard'] is False and pipe.messages[1]['text'] is None


def test_benchmark_exits_failed_when_a_native_call_errors(tmp_path, monkeypatch, capsys):
    import sys
    from tools import benchmark_asr_runtime as bench
    wav = make_wav(tmp_path/'sample.wav')
    model = tmp_path/'model.cact'
    model.write_bytes(b'fake')
    monkeypatch.setattr(sys, 'argv', ['benchmark_asr_runtime.py', str(wav), '--model', str(model), '--repeats', '1'])
    monkeypatch.setattr(bench, 'version', lambda _: 'test')
    monkeypatch.setattr(bench, 'run_experiment', lambda *args, **kwargs: iter([{'heard': False, 'error': 'RuntimeError', 'load_s': .1}]))
    assert bench.main() == 1
    report = json.loads(capsys.readouterr().out)
    assert report['variants'][0]['failure'] == 'runtime_call_failed'
    assert str(wav) not in json.dumps(report)


def test_runtime_abstains_on_oversized_output_without_truncating(tmp_path, monkeypatch):
    wav = make_wav(tmp_path/'synthetic.wav')
    model = tmp_path/'model.cact'
    model.write_bytes(b'fake')
    monkeypatch.setenv('ASR_ENABLED', '1')
    monkeypatch.setenv('ASR_MODEL_PATH', str(model))
    class FakeRuntime:
        model_path = str(model)
        def run(self, path, deadline):
            return 'x'*4001
        def close(self):
            pass
    monkeypatch.setattr(asr, '_runtime', FakeRuntime())
    assert asr.transcribe(wav) is None


def test_disabling_feature_releases_idle_worker(monkeypatch):
    import threading
    class Runtime:
        closed = False
        def close(self):
            self.closed = True
    runtime = Runtime()
    monkeypatch.setattr(asr, '_runtime', runtime)
    monkeypatch.setattr(asr, '_lock', threading.Lock())
    monkeypatch.delenv('ASR_ENABLED', raising=False)
    assert asr.transcribe('unused') is None
    assert runtime.closed and asr._runtime is None


def test_disabling_does_not_kill_inflight_request(monkeypatch):
    import threading
    class Runtime:
        closed = False
        def close(self):
            self.closed = True
    runtime = Runtime()
    lock = threading.Lock()
    lock.acquire()
    monkeypatch.setattr(asr, '_runtime', runtime)
    monkeypatch.setattr(asr, '_lock', lock)
    monkeypatch.delenv('ASR_ENABLED', raising=False)
    try:
        assert asr.transcribe('unused') is None
        assert not runtime.closed
    finally:
        lock.release()


def test_model_replacement_at_same_path_reloads_worker(tmp_path, monkeypatch):
    import threading
    wav = make_wav(tmp_path/'input.wav')
    model = tmp_path/'model.cact'
    model.write_bytes(b'first-version')
    made = []
    class Runtime:
        def __init__(self, model_path):
            self.model_path = model_path
            self.closed = False
            made.append(self)
        def run(self, path, deadline):
            return 'I have no pain'
        def close(self):
            self.closed = True
    monkeypatch.setenv('ASR_ENABLED', '1')
    monkeypatch.setenv('ASR_MODEL_PATH', str(model))
    monkeypatch.setattr(asr, '_runtime', None)
    monkeypatch.setattr(asr, '_runtime_signature', None)
    monkeypatch.setattr(asr, '_lock', threading.Lock())
    monkeypatch.setattr(asr, '_Runtime', Runtime)
    try:
        assert asr.transcribe(wav) == 'I have no pain'
        assert asr.transcribe(wav) == 'I have no pain'
        assert len(made) == 1
        model.write_bytes(b'second-model-version-longer')
        assert asr.transcribe(wav) == 'I have no pain'
        assert len(made) == 2 and made[0].closed
    finally:
        asr._reset()


# Top-level functions are picklable by multiprocessing spawn. No ASR dependency.
def _test_hanging_worker(pipe, path):
    import time
    time.sleep(60)


def _test_crashing_worker(pipe, path):
    import os
    os._exit(3)


def _test_healthy_worker(pipe, path):
    pipe.send(True)
    try:
        while True:
            pipe.recv()
            pipe.send('I have no pain')
    except EOFError:
        pass
    finally:
        pipe.close()


@pytest.mark.parametrize('bad_worker', [_test_hanging_worker, _test_crashing_worker])
def test_real_worker_failure_is_cleaned_and_next_request_recovers(tmp_path, monkeypatch, bad_worker):
    import threading
    wav = make_wav(tmp_path/'input.wav')
    model = tmp_path/'fake.cact'
    model.write_bytes(b'fake')
    created = []
    original = asr._Runtime
    def create(path):
        runtime = original(path)
        created.append(runtime)
        return runtime
    monkeypatch.setenv('ASR_ENABLED', '1')
    monkeypatch.setenv('ASR_MODEL_PATH', str(model))
    monkeypatch.setattr(asr, '_runtime', None)
    monkeypatch.setattr(asr, '_runtime_signature', None)
    monkeypatch.setattr(asr, '_lock', threading.Lock())
    monkeypatch.setattr(asr, '_Runtime', create)
    monkeypatch.setattr(asr, '_worker', bad_worker)
    monkeypatch.setattr(asr, 'TIMEOUT_SECONDS', .3)
    try:
        start = time.monotonic()
        assert asr.transcribe(wav) is None
        assert time.monotonic()-start < 3
        assert asr._runtime is None
        assert not created[0].process.is_alive()
        monkeypatch.setattr(asr, '_worker', _test_healthy_worker)
        monkeypatch.setattr(asr, 'TIMEOUT_SECONDS', 5)
        assert asr.transcribe(wav) == 'I have no pain'
        assert len(created) == 2
    finally:
        asr._reset()


@pytest.fixture
def detailed_runtime(tmp_path, monkeypatch):
    import threading
    wav = make_wav(tmp_path/'synthetic.wav')
    model = tmp_path/'fake.cact'
    model.write_bytes(b'fake')
    monkeypatch.setenv('ASR_ENABLED', '1')
    monkeypatch.setenv('ASR_MODEL_PATH', str(model))
    monkeypatch.setattr(asr, '_runtime', None)
    monkeypatch.setattr(asr, '_runtime_signature', None)
    monkeypatch.setattr(asr, '_lock', threading.Lock())
    def install(reply):
        class Runtime:
            closed = False
            def __init__(self, model_path):
                self.model_path = model_path
            def run(self, path, deadline):
                if isinstance(reply, Exception):
                    raise reply
                return reply
            def close(self):
                self.closed = True
        monkeypatch.setattr(asr, '_Runtime', Runtime)
    yield wav, install
    asr._reset()


@pytest.mark.parametrize('reply,status,reason', [
    ('I have no pain', 'recognized', None),
    (None, 'abstained', 'no_text'),
    ('   ', 'abstained', 'no_text'),
    ({'status':'recognized','text':'I cannot cope','reason':None}, 'recognized', None),
    ({'status':'abstained','text':None,'reason':'no_text'}, 'abstained', 'no_text'),
    ({'status':'failed','text':None,'reason':'decoder_error'}, 'failed', 'decoder_error'),
    ({'status':'failed','text':None,'reason':'invalid_output'}, 'failed', 'invalid_output'),
    ({'status':'failed','text':None,'reason':'private path secret'}, 'failed', 'invalid_output'),
    (['pain'], 'failed', 'invalid_output'),
    ('x'*4001, 'failed', 'invalid_output'),
    (TimeoutError('private filename'), 'failed', 'timeout'),
    (EOFError('private filename'), 'failed', 'worker_unavailable'),
    (RuntimeError('private transcript'), 'failed', 'runtime_error'),
    (asr._ModelUnavailable('private model path'), 'failed', 'model_unavailable'),
])
def test_detailed_outcomes_distinguish_failures_without_leaking_details(detailed_runtime, reply, status, reason):
    wav, install = detailed_runtime
    install(reply)
    result = asr.transcribe_detailed(wav)
    assert result['status'] == status and result['reason'] == reason
    assert set(result) == {'status', 'reason', 'text'}
    assert 'private' not in json.dumps(result)
    if status == 'recognized':
        assert isinstance(result['text'], str)
    else:
        assert result['text'] is None


def test_detailed_configuration_and_input_failures(detailed_runtime, monkeypatch):
    wav, install = detailed_runtime
    install('I have no pain')
    assert asr.transcribe_detailed(wav, language='hi')['reason'] == 'unsupported_language'
    assert asr.transcribe_detailed('/missing/input.wav')['reason'] == 'invalid_audio'
    monkeypatch.delenv('ASR_MODEL_PATH')
    assert asr.transcribe_detailed(wav)['reason'] == 'model_unavailable'
    monkeypatch.setenv('ASR_ENABLED','0')
    assert asr.transcribe_detailed(wav)['reason'] == 'disabled'
    assert asr.transcribe(wav) is None


def test_detailed_busy_is_not_confused_with_no_speech(detailed_runtime, monkeypatch):
    wav, install = detailed_runtime
    install(None)
    monkeypatch.setattr(asr, 'TIMEOUT_SECONDS', .01)
    asr._lock.acquire()
    try:
        assert asr.transcribe_detailed(wav)['reason'] == 'busy'
    finally:
        asr._lock.release()


def test_legacy_text_contract_stays_unchanged(detailed_runtime):
    wav, install = detailed_runtime
    install({'status':'recognized','reason':None,'text':'I have no pain'})
    assert asr.transcribe(wav) == 'I have no pain'


@pytest.mark.parametrize('response', [
    {'status': 'recognized', 'reason': 'decoder_error', 'text': 'I am fine'},
    {'status': 'recognized', 'reason': None, 'text': '  '},
    {'status': 'recognized', 'reason': None, 'text': None},
])
def test_malformed_recognized_worker_response_fails_closed(response):
    assert asr._normalise_response(response) == {
        'status': 'failed', 'reason': 'invalid_output', 'text': None
    }
