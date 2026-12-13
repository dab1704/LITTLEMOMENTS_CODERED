"""English-only offline Shruti experiment. Does not import or modify the backend.

Usage: ASR_MODEL_PATH=/absolute/shruti.cact python tools/try_asr.py clip.wav
Input: PCM16 mono WAV at 16 kHz. Prints transcripts to this terminal only.
Use synthetic or explicitly consented test recordings; never data/voice/.
"""
import argparse
import json
import math
import multiprocessing as mp
import os
from pathlib import Path
try:
    import resource      # not on Windows
except ImportError:
    resource = None
import sys
import time
import wave


MAX_TRANSCRIPT_CHARS = 4000


def worker(pipe, model_path, keywords=None):
    os.environ['CACTUS_TELEMETRY'] = '0'
    try:
        from cactus import Whistle, set_threads
        start = time.perf_counter()
        set_threads(2)
        model = Whistle(model_path)
        pipe.send({'ready': True, 'load_s': time.perf_counter() - start})
        while True:
            path = pipe.recv()
            if path is None:
                break
            start = time.perf_counter()
            try:
                result = model.transcribe(path, language='en', keywords=keywords or None)
                text = result.get('text')
                text = text.strip() if isinstance(text, str) and 0 < len(text.strip()) <= MAX_TRANSCRIPT_CHARS else None
                rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else None
                reply = {'heard': bool(text), 'text': text or None, 'inference_s': time.perf_counter() - start}
                if rss is not None:      # the memory figure needs the Unix-only 'resource' module: skipped on Windows
                    reply['process_peak_rss_mb'] = rss / (1024**2 if sys.platform == 'darwin' else 1024)
                pipe.send(reply)
            except Exception as error:
                pipe.send({'heard': False, 'text': None, 'error': type(error).__name__})
    except Exception as error:
        pipe.send({'ready': False, 'error': type(error).__name__})
    finally:
        pipe.close()


def validate_wav(path):
    path = Path(path).resolve(strict=True)
    if any(path.parts[index:index+2] == ('data', 'voice') for index in range(len(path.parts)-1)):
        raise ValueError('Volunteer voice directory is excluded')
    with wave.open(str(path), 'rb') as audio:
        if (audio.getnchannels(), audio.getframerate(), audio.getsampwidth(), audio.getcomptype()) != (1, 16000, 2, 'NONE'):
            raise ValueError('Use PCM16 mono WAV at 16000 Hz')
        if not audio.getnframes():
            raise ValueError('Empty WAV is not a benchmark clip')
        remaining = audio.getnframes()
        while remaining:
            frames = min(remaining, 16000)
            if len(audio.readframes(frames)) != frames * 2:
                raise ValueError('Truncated WAV data')
            remaining -= frames
        return audio.getnframes() / audio.getframerate()


def validate_keywords(values):
    import re
    if not isinstance(values, (list, tuple)) or any(not isinstance(value, str) for value in values):
        raise ValueError('Hints must be a list of strings')
    if len(values) > 16:
        raise ValueError('At most 16 experimental hints are allowed')
    clean = []
    for value in values:
        word = value.strip().lower()
        if not re.fullmatch(r"[a-z]+(?:[ '-][a-z]+){0,3}", word) or len(word) > 48:
            raise ValueError('Hints must be short English words or phrases')
        if word not in clean:
            clean.append(word)
    return clean


def run_experiment(paths, model_path, timeout=20, repeats=1, *, keywords=None):
    keywords = validate_keywords(keywords or [])
    if not math.isfinite(timeout) or timeout <= 0 or not isinstance(repeats, int) or repeats < 1:
        raise ValueError('Timeout must be finite and positive, repeats must be a positive integer')
    paths = [Path(path).resolve(strict=True) for path in paths]
    if not paths:
        raise ValueError('At least one WAV is required')
    for path in paths:
        validate_wav(path)
    ctx = mp.get_context('spawn')
    parent, child = ctx.Pipe()
    process = ctx.Process(target=worker, args=(child, str(model_path), keywords), daemon=True)
    try:
        process.start()
    except Exception:
        parent.close()
        child.close()
        raise
    child.close()
    try:
        if not parent.poll(timeout):
            raise TimeoutError('Model loading exceeded time limit')
        ready = parent.recv()
        if not ready.get('ready'):
            raise RuntimeError('Model failed to load: ' + ready.get('error', 'unknown'))
        for path in paths:
            duration = validate_wav(path)
            for iteration in range(repeats):
                parent.send(str(path))
                if not parent.poll(timeout):
                    raise TimeoutError('Inference exceeded time limit; worker will be killed')
                result = parent.recv()
                if not isinstance(result, dict) or not isinstance(result.get('heard'), bool):
                    raise RuntimeError('Invalid runtime response')
                yield {'file': path.name, 'iteration': iteration + 1, 'duration_s': duration,
                       'load_s': ready['load_s'], **result}
        parent.send(None)
    finally:
        process.join(timeout=.5)
        if process.is_alive():
            process.terminate()
            process.join(timeout=2)
        if process.is_alive():
            process.kill()
            process.join()
        parent.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', type=Path, nargs='+')
    parser.add_argument('--model', type=Path, default=os.environ.get('ASR_MODEL_PATH'))
    parser.add_argument('--timeout', type=float, default=20)
    parser.add_argument('--repeats', type=int, default=1)
    parser.add_argument('--keywords', nargs='*', default=[], help='Experimental hints only; no automatic substitutions')
    parser.add_argument('--metrics-only', action='store_true', help='Omit transcript and filenames from output')
    args = parser.parse_args()
    if not args.model or not args.model.is_file():
        parser.error('Set ASR_MODEL_PATH or --model to the downloaded .cact file outside Git')
    if not math.isfinite(args.timeout) or args.timeout <= 0 or args.repeats < 1:
        parser.error('Timeout and repeat count must be positive')
    try:
        args.keywords = validate_keywords(args.keywords)
    except ValueError as error:
        parser.error(str(error))
    try:
        paths = [path.resolve(strict=True) for path in args.wav]
        for path in paths:
            validate_wav(path)
    except (OSError, ValueError, EOFError, wave.Error):
        parser.error('Invalid WAV input; use a complete PCM16 mono 16 kHz WAV outside volunteer data')
    try:
        for result in run_experiment(paths, args.model.resolve(), args.timeout, args.repeats, keywords=args.keywords):
            if args.metrics_only:
                result.pop('text', None)
                result.pop('file', None)
            print(json.dumps(result), flush=True)
    except (TimeoutError, RuntimeError, EOFError) as error:
        print(json.dumps({'heard': False, 'text': None, 'error': str(error)}), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
