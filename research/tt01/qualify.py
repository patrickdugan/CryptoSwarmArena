"""Reproduce and verify the frozen TT-01 pilot in two cold CPU processes."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import zlib

if __package__:
    from . import audit_splits, tt01
else:
    import audit_splits
    import tt01


ROOT = Path(__file__).resolve().parent
MEMORY_CAP = 6 * 1024 ** 3
STABLE_KEYS = ('manifest', 'aggregate', 'per_family')


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def file_digest(path: Path, *, decompress: bool = False) -> str:
    digest = hashlib.sha256()
    opener = gzip.open if decompress else open
    with opener(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def stable_digest(result: dict) -> str:
    return tt01.receipt({key: result[key] for key in STABLE_KEYS})


def _run(command: list[str], log: Path, seed: int) -> None:
    env = dict(os.environ, PYTHONHASHSEED=str(seed))
    with log.open('w', encoding='utf-8') as stream:
        completed = subprocess.run(command, cwd=ROOT, env=env, stdout=stream,
                                   stderr=subprocess.STDOUT, timeout=180)
    require(completed.returncode == 0,
            f'command failed with exit {completed.returncode}; inspect {log}')


def _check_exports(directory: Path, result: dict) -> None:
    templates = json.loads((directory / 'templates.json').read_text())
    combined = {}
    for split, (_, variants) in tt01.SPLITS.items():
        subset = json.loads((directory / f'{split}_templates.json').read_text())
        expected = {key: value for key, value in templates.items()
                    if value['variant'] in variants}
        require(subset == expected, f'{split} template export differs from its assigned variants')
        require(not (set(combined) & set(subset)), 'template ID appears in multiple splits')
        combined.update(subset)
    require(combined == templates, 'split templates do not cover the full catalog')
    with (directory / 'confirmation_metrics.csv').open(newline='', encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
    expected = {key: value for key, value in result['per_family'].items() if '/confirm/' in key}
    require(len(rows) == len(expected), 'confirmation CSV row count differs from results')
    seen = set()
    for row in rows:
        key = f'{row["family"]}/confirm/{row["policy"]}'
        require(key in expected and key not in seen, 'unexpected or repeated confirmation CSV row')
        require({field: float(value) for field, value in row.items()
                 if field not in ('family', 'policy')} == expected[key],
                f'confirmation CSV values differ for {key}')
        seen.add(key)


def qualify(output: Path) -> dict:
    """Run the complete frozen allocation and fail on any evidence mismatch."""
    require(sys.platform == 'linux', 'the qualification runner requires Linux for its memory cap')
    output = Path(output).resolve()
    require(not output.exists() or (output.is_dir() and not any(output.iterdir())),
            'qualification needs an empty output directory to preserve earlier receipts')
    reference = json.loads((ROOT / 'reference.json').read_text())
    output.mkdir(parents=True, exist_ok=True)
    prior_limit = resource.getrlimit(resource.RLIMIT_AS)
    finite_limits = [limit for limit in prior_limit if limit != resource.RLIM_INFINITY]
    applied_limit = min([MEMORY_CAP, *finite_limits])
    resource.setrlimit(resource.RLIMIT_AS, (applied_limit, prior_limit[1]))
    results = []
    try:
        for index, seed in enumerate((0, 23), 1):
            directory = output / f'run-{index}'
            _run([sys.executable, str(ROOT / 'tt01.py'), '--out', str(directory)],
                 output / f'campaign-{index}.log', seed)
            _run([sys.executable, str(ROOT / 'verify.py'), str(directory)],
                 output / f'verify-{index}.log', seed)
            result = json.loads((directory / 'results.json').read_text())
            verification = json.loads((directory / 'verification.json').read_text())
            require(stable_digest(result) == reference['metrics_sha256'],
                    f'run {index} differs from the frozen labels, splits or baseline metrics')
            require(verification == reference['verification'],
                    f'run {index} failed to reproduce the complete independent replay')
            archive = directory / 'train_traces.jsonl.gz'
            raw_digest = file_digest(archive, decompress=True)
            require(raw_digest == reference['train_jsonl_sha256'],
                    f'run {index} training JSONL differs from the frozen reference')
            _check_exports(directory, result)
            results.append({
                'run': index,
                'python_hash_seed': seed,
                'metrics_sha256': stable_digest(result),
                'train_jsonl_sha256': raw_digest,
                'train_gzip_sha256': file_digest(archive),
                'elapsed_seconds': result['elapsed_seconds'],
                'peak_rss_kib_linux': result['peak_rss_kib_linux'],
                'verification': verification,
            })
        require(results[0]['train_gzip_sha256'] == results[1]['train_gzip_sha256'],
                'cold runs produced different compressed training archives')
        split_audit = audit_splits.audit()
        (output / 'split_audit.json').write_text(
            json.dumps(split_audit, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        report = {
            'schema': 'tt01.qualification.v1',
            'status': 'PASS',
            'reference_commit': reference['source_commit'],
            'memory_limit_bytes': applied_limit,
            'python': platform.python_version(),
            'zlib': zlib.ZLIB_RUNTIME_VERSION,
            'runs': results,
            'reference_gzip_matches': all(
                row['train_gzip_sha256'] == reference['train_gzip_sha256'] for row in results),
            'source_sha256': {
                path.name: file_digest(path)
                for path in sorted(ROOT.glob('*.py'))
            },
            'reference_sha256': file_digest(ROOT / 'reference.json'),
            'split_audit_sha256': file_digest(output / 'split_audit.json'),
            'confirmation_templates_matching_train_under_fact_renaming':
                split_audit['split_pairs']['train_confirm']['right_template_matches_under_renaming'],
            'model_evaluation': 'not_run',
            'lean_verification': 'separate_check_lean_receipt',
        }
        (output / 'qualification.json').write_text(
            json.dumps(report, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        return report
    finally:
        resource.setrlimit(resource.RLIMIT_AS, prior_limit)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('output/tt01'),
                        help='empty directory for both runs, logs and qualification receipt')
    args = parser.parse_args(argv)
    try:
        result = qualify(args.out)
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f'TT-01 qualification failed: {exc}\n')
    print(json.dumps({
        'status': result['status'],
        'episodes_per_run': sum(size for size, _ in tt01.SPLITS.values()) * len(tt01.FAMILIES),
        'training_receipts_per_run': result['runs'][0]['verification']['verified_train_receipts'],
        'reference_gzip_matches': result['reference_gzip_matches'],
        'report': str(args.out.resolve() / 'qualification.json'),
    }, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
