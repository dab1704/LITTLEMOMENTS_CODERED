"""English-only offline Shruti experiment. Does not import or modify the backend.

Usage: ASR_MODEL_PATH=/absolute/shruti.cact python tools/try_asr.py clip.wav
Input: PCM16 mono WAV at 16 kHz. Prints transcripts to this terminal only.
Use synthetic or explicitly consented test recordings; never data/voice/.
"""
import argparse
import json
import multiprocessing as mp
import os
from pathlib import Path
import resource
import sys
import time
import wave


def worker(pipe, model_path):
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
                result = model.transcribe(path, language='en')
                text = str(result.get('text') or '').strip()
                rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                pipe.send({'heard': bool(text), 'text': text or None,
                           'inference_s': time.perf_counter() - start,
                           'process_peak_rss_mb': rss / (1024**2 if sys.platform == 'darwin' else 1024)})
            except Exception as error:
                pipe.send({'heard': False, 'text': None, 'error': type(error).__name__})
    except Exception as error:
        pipe.send({'ready': False, 'error': type(error).__name__})
    finally:
        pipe.close()


def validate_wav(path):
    if 'data/voice' in path.as_posix():
        raise ValueError('Volunteer voice directory is excluded')
    with wave.open(str(path), 'rb') as audio:
        if (audio.getnchannels(), audio.getframerate(), audio.getsampwidth(), audio.getcomptype()) != (1, 16000, 2, 'NONE'):
            raise ValueError('Use PCM16 mono WAV at 16000 Hz')
        return audio.getnframes() / audio.getframerate()


def run_experiment(paths, model_path, timeout=20, repeats=1):
    ctx = mp.get_context('spawn')
    parent, child = ctx.Pipe()
    process = ctx.Process(target=worker, args=(child, str(model_path)), daemon=True)
    process.start()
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
    args = parser.parse_args()
    if not args.model or not args.model.is_file():
        parser.error('Set ASR_MODEL_PATH or --model to the downloaded .cact file outside Git')
    if args.timeout <= 0 or args.repeats < 1:
        parser.error('Timeout and repeat count must be positive')
    paths = [path.resolve(strict=True) for path in args.wav]
    for path in paths:
        validate_wav(path)
    try:
        for result in run_experiment(paths, args.model.resolve(), args.timeout, args.repeats):
            print(json.dumps(result), flush=True)
    except (TimeoutError, RuntimeError, EOFError) as error:
        print(json.dumps({'heard': False, 'text': None, 'error': str(error)}), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
