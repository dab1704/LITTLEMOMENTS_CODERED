"""Runtime-only comparison, independent of Prinshu's accuracy evaluator.

Reports metrics and input hashes, never transcript text or original filenames.
Baseline uses no hints; an experimental second variant uses --keywords.
"""
import argparse
import hashlib
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import platform
import statistics
import time
import wave

try:
    from .try_asr import run_experiment, validate_keywords, validate_wav
except ImportError:  # Direct command-line invocation.
    from try_asr import run_experiment, validate_keywords, validate_wav


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def summarise(rows, total_expected):
    elapsed = [row['inference_s'] for row in rows if 'inference_s' in row]
    if not elapsed:
        return {'expected_calls': total_expected, 'completed_calls': len(rows), 'uncompleted_calls': max(0, total_expected-len(rows)), 'timed_calls': 0}
    ordered = sorted(elapsed)
    return {
        'expected_calls': total_expected, 'completed_calls': len(rows),
        'uncompleted_calls': max(0, total_expected-len(rows)),
        'error_calls': sum('error' in row for row in rows),
        'timed_calls': len(elapsed), 'heard_calls': sum(row.get('heard') is True for row in rows),
        'abstained_calls': sum(row.get('heard') is False for row in rows),
        'median_inference_s': statistics.median(elapsed),
        'p95_inference_s': ordered[math.ceil(.95 * len(ordered)) - 1],
        'p95_sample_warning': len(ordered) < 20,
        'model_load_s': rows[0]['load_s'],
        'peak_process_rss_mib': max(row.get('process_peak_rss_mb', 0) for row in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', nargs='+', type=Path)
    parser.add_argument('--model', type=Path, default=os.getenv('ASR_MODEL_PATH'))
    parser.add_argument('--keywords', nargs='*', default=[])
    parser.add_argument('--repeats', type=int, default=20)
    parser.add_argument('--timeout', type=float, default=20)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if not args.model or not args.model.is_file():
        parser.error('Supply --model or ASR_MODEL_PATH')
    if args.repeats < 1 or not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error('Repeats and timeout must be positive')
    try:
        keywords = validate_keywords(args.keywords)
        paths = [path.resolve(strict=True) for path in args.wav]
        fixtures = [{'case_id': f'clip_{index:03}', 'sha256': digest(path), 'duration_s': validate_wav(path)}
                    for index, path in enumerate(paths, 1)]
    except (ValueError, OSError, EOFError, wave.Error) as error:
        parser.error(type(error).__name__ + ': invalid benchmark input')
    report = {
        'scope': 'local_runtime_not_accuracy_or_clinical_validation',
        'platform': platform.system() + ' ' + platform.machine(),
        'python': platform.python_version(), 'cactus_compute': version('cactus-compute'),
        'model_sha256': digest(args.model), 'model_bytes': args.model.stat().st_size,
        'language': 'en', 'threads': 2, 'repeats_per_clip': args.repeats,
        'inputs': fixtures, 'variants': [],
    }
    for label, hints in [('baseline', [])] + ([('experimental_hints', keywords)] if keywords else []):
        rows = []
        start = time.perf_counter()
        failure = None
        try:
            for row in run_experiment(paths, args.model, args.timeout, args.repeats, keywords=hints):
                # Consume hypotheses in memory only, then immediately discard them.
                row.pop('text', None)
                row.pop('file', None)
                rows.append(row)
        except (TimeoutError, RuntimeError, EOFError, OSError):
            failure = 'runtime_failed_or_timed_out'
        if failure is None and any('error' in row for row in rows):
            failure = 'runtime_call_failed'
        report['variants'].append({'name': label, 'keywords': hints,
                                   'wall_s': time.perf_counter() - start,
                                   'failure': failure, **summarise(rows, len(paths) * args.repeats)})
    payload = json.dumps(report, indent=2) + '\n'
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end='')
    return int(any(row['failure'] for row in report['variants']))


if __name__ == '__main__':
    raise SystemExit(main())
