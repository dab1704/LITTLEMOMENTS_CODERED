"""Local transcription, off by default. Audio and transcripts are never logged here.

A separate process lets us actually terminate native inference on timeout.
The model is loaded lazily once per worker and reused for subsequent calls.
"""
import atexit
import multiprocessing as mp
import os
from pathlib import Path
import threading
import time
import wave

TIMEOUT_SECONDS = 20
WARM_UP_SECONDS = 120      # a slow free server may need this long to load the model the first time
MAX_TRANSCRIPT_CHARS = 4000
_lock = threading.Lock()
_runtime = None
_runtime_signature = None


def store_transcript_enabled():
    """Integration switch only; this module never persists a transcript."""
    return os.getenv('STORE_TRANSCRIPT', '0') == '1'


def _worker(pipe, model_path):
    os.environ['CACTUS_TELEMETRY'] = '0'
    try:
        from cactus import Whistle, set_threads
        set_threads(2)
        model = Whistle(model_path)
        pipe.send(True)
        while True:
            path = pipe.recv()
            try:
                result = model.transcribe(path, language='en')
                text = result.get('text')
                if text is not None and not isinstance(text, str):
                    pipe.send(_outcome('failed', 'invalid_output'))
                elif isinstance(text, str) and len(text.strip()) > MAX_TRANSCRIPT_CHARS:
                    pipe.send(_outcome('failed', 'invalid_output'))
                elif not text or not text.strip():
                    pipe.send(_outcome('abstained', 'no_text'))
                else:
                    pipe.send(_outcome('recognized', None, text.strip()))
            except Exception:
                pipe.send(_outcome('failed', 'decoder_error'))
    except Exception:
        try:
            pipe.send(False)
        except (BrokenPipeError, EOFError, OSError):
            pass
    finally:
        pipe.close()


class _ModelUnavailable(RuntimeError):
    pass


class _Runtime:
    def __init__(self, model_path):
        self.model_path = model_path
        context = mp.get_context('spawn')
        self.pipe, child = context.Pipe()
        self.process = context.Process(target=_worker, args=(child, model_path), daemon=True)
        self.ready = False
        try:
            self.process.start()
        except Exception:
            self.pipe.close()
            raise
        finally:
            child.close()

    def receive(self, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not self.pipe.poll(remaining):
            raise TimeoutError('ASR deadline exceeded')
        return self.pipe.recv()

    def run(self, wav_path, deadline):
        if not self.ready:
            if self.receive(deadline) is not True:
                raise _ModelUnavailable('ASR runtime unavailable')
            self.ready = True
        self.pipe.send(wav_path)
        return self.receive(deadline)

    def close(self):
        try:
            if self.process.is_alive():
                self.process.terminate()
                self.process.join(.2)
                if self.process.is_alive():
                    self.process.kill()
                    self.process.join(.2)
        finally:
            self.pipe.close()


def _reset():
    global _runtime, _runtime_signature
    runtime, _runtime = _runtime, None
    _runtime_signature = None
    if runtime is not None:
        try:
            runtime.close()
        except Exception:
            pass


atexit.register(_reset)


def _outcome(status, reason, text=None):
    # Reason is a fixed code, never exception text, filenames or transcript logs.
    return {'status': status, 'reason': reason, 'text': text}


def _normalise_response(value):
    # Accept legacy strings/None so existing test doubles and callers keep working.
    if isinstance(value, dict):
        status, reason, text = value.get('status'), value.get('reason'), value.get('text')
        if status == 'recognized' and reason is None and isinstance(text, str) and text.strip():
            return _normalise_response(text)
        if status == 'abstained' and reason == 'no_text' and text is None:
            return _outcome('abstained', 'no_text')
        if status == 'failed' and reason in ('decoder_error', 'invalid_output') and text is None:
            return _outcome('failed', reason)
        return _outcome('failed', 'invalid_output')
    if value is None or isinstance(value, str) and not value.strip():
        return _outcome('abstained', 'no_text')
    if not isinstance(value, str) or len(value.strip()) > MAX_TRANSCRIPT_CHARS:
        return _outcome('failed', 'invalid_output')
    return _outcome('recognized', None, value.strip())


def warm_up():
    """Load the model once, before the first request. True if it loaded. Never raises."""
    global _runtime, _runtime_signature
    try:
        model = Path(os.environ['ASR_MODEL_PATH']).resolve(strict=True)
        with _lock:
            _reset()
            status = model.stat()
            _runtime = _Runtime(str(model))
            _runtime_signature = (str(model), status.st_ino, status.st_size, status.st_mtime_ns)
            if _runtime.receive(time.monotonic() + WARM_UP_SECONDS) is not True:
                raise _ModelUnavailable('ASR runtime unavailable')
            _runtime.ready = True
        return True
    except Exception:
        _reset()
        return False


def transcribe_detailed(wav_path, language='en'):
    """Optional evaluation interface. No exception/path data or persistence.

    status is recognized/abstained/failed. no_text does NOT prove silence:
    it means the decoder returned no usable text. Operational failures have
    separate fixed reason codes. The legacy transcribe() wrapper is unchanged.
    """
    global _runtime, _runtime_signature
    if os.getenv('ASR_ENABLED', '0') != '1':
        if _lock.acquire(blocking=False):
            try:
                _reset()
            finally:
                _lock.release()
        return _outcome('failed', 'disabled')
    if language != 'en':
        return _outcome('failed', 'unsupported_language')
    deadline = time.monotonic() + TIMEOUT_SECONDS
    try:
        path = Path(wav_path).resolve(strict=True)
        if not path.is_file():
            return _outcome('failed', 'invalid_audio')
    except Exception:
        return _outcome('failed', 'invalid_audio')
    if any(path.parts[index:index + 2] == ('data', 'voice') for index in range(len(path.parts)-1)):
        return _outcome('failed', 'excluded_audio')
    try:
        model = Path(os.environ['ASR_MODEL_PATH']).resolve(strict=True)
        if not model.is_file():
            return _outcome('failed', 'model_unavailable')
    except Exception:
        return _outcome('failed', 'model_unavailable')
    try:
        with wave.open(str(path), 'rb') as audio:
            if (audio.getnchannels(), audio.getframerate(), audio.getsampwidth(), audio.getcomptype()) != (1, 16000, 2, 'NONE') or not audio.getnframes():
                return _outcome('failed', 'invalid_audio')
            remaining = audio.getnframes()
            while remaining:
                if time.monotonic() >= deadline:
                    return _outcome('failed', 'timeout')
                frames = min(remaining, 16000)
                if len(audio.readframes(frames)) != frames * 2:
                    return _outcome('failed', 'invalid_audio')
                remaining -= frames
    except Exception:
        return _outcome('failed', 'invalid_audio')
    acquired = False
    try:
        acquired = _lock.acquire(timeout=max(0, deadline-time.monotonic()))
        if not acquired:
            return _outcome('failed', 'busy')
        status = model.stat()
        signature = (str(model), status.st_ino, status.st_size, status.st_mtime_ns)
        if _runtime is None or _runtime.model_path != str(model) or (_runtime_signature is not None and _runtime_signature != signature):
            _reset()
            _runtime = _Runtime(str(model))
            _runtime_signature = signature
        result = _normalise_response(_runtime.run(str(path), deadline))
        if result['status'] == 'failed':
            _reset()
        return result
    except _ModelUnavailable:
        if acquired:
            _reset()
        return _outcome('failed', 'model_unavailable')
    except TimeoutError:
        if acquired:
            _reset()
        return _outcome('failed', 'timeout')
    except (EOFError, BrokenPipeError, OSError):
        if acquired:
            _reset()
        return _outcome('failed', 'worker_unavailable')
    except Exception:
        if acquired:
            _reset()
        return _outcome('failed', 'runtime_error')
    finally:
        if acquired:
            _lock.release()


def transcribe(wav_path, language='en'):
    """Backward-compatible transient text/None API. Safety gate remains external."""
    return transcribe_detailed(wav_path, language)['text']
