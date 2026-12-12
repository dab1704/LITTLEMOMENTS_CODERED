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
MAX_TRANSCRIPT_CHARS = 4000
_lock = threading.Lock()
_runtime = None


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
                pipe.send(text.strip() if isinstance(text, str) and 0 < len(text.strip()) <= MAX_TRANSCRIPT_CHARS else None)
            except Exception:
                pipe.send(None)
    except Exception:
        try:
            pipe.send(False)
        except (BrokenPipeError, EOFError, OSError):
            pass
    finally:
        pipe.close()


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
                raise RuntimeError('ASR runtime unavailable')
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
    global _runtime
    runtime, _runtime = _runtime, None
    if runtime is not None:
        try:
            runtime.close()
        except Exception:
            pass


atexit.register(_reset)


def transcribe(wav_path, language='en'):
    """Return ephemeral text or None. Never updates alerts or imports safety rules.

    The 20-second budget includes lock wait, lazy model load and inference.
    Requires PCM16 mono 16 kHz WAV. Call the existing gate on returned text
    before classifying it. A timeout or failure must not replace a voice result.
    """
    global _runtime
    if os.getenv('ASR_ENABLED', '0') != '1' or language != 'en':
        return None
    deadline = time.monotonic() + TIMEOUT_SECONDS
    acquired = False
    try:
        path = Path(wav_path).resolve(strict=True)
        if any(path.parts[index:index + 2] == ('data', 'voice') for index in range(len(path.parts) - 1)):
            return None
        model = Path(os.environ['ASR_MODEL_PATH']).resolve(strict=True)
        if not model.is_file() or not path.is_file():
            return None
        with wave.open(str(path), 'rb') as audio:
            if (audio.getnchannels(), audio.getframerate(), audio.getsampwidth(), audio.getcomptype()) != (1, 16000, 2, 'NONE') or not audio.getnframes():
                return None
            # Do not trust a WAV header whose declared frames are missing.
            remaining = audio.getnframes()
            while remaining:
                frames = min(remaining, 16000)
                if len(audio.readframes(frames)) != frames * 2:
                    return None
                remaining -= frames
        acquired = _lock.acquire(timeout=max(0, deadline-time.monotonic()))
        if not acquired:
            return None
        if _runtime is None or _runtime.model_path != str(model):
            _reset()
            _runtime = _Runtime(str(model))
        result = _runtime.run(str(path), deadline)
        return result.strip() if isinstance(result, str) and 0 < len(result.strip()) <= MAX_TRANSCRIPT_CHARS else None
    except Exception:
        if acquired:
            _reset()
        return None
    finally:
        if acquired:
            _lock.release()
