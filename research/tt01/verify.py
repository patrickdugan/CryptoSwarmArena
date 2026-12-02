"""Independent finite-world replay of exported TT-01 training certificates.

A content hash detects changed bytes. Acceptance also requires the complete,
strictly typed training corpus and a successful replay against the public rules.
Verification remains active when Python is run with ``-O`` or ``-OO``.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

if __package__:
    from . import tt01 as t
else:
    import tt01 as t


class VerificationError(ValueError):
    """An archive, record, or certificate failed independent verification."""


RECORD_KEYS = frozenset({
    'episode_id', 'split', 'family', 'variant', 'template_id',
    'initial_evidence', 'steps', 'label', 'terminal_action', 'certificate',
    'receipt_type', 'receipt_sha256',
})
STEP_KEYS = frozenset({'action', 'field', 'observed', 'candidate_worlds_before'})
CERTIFICATE_KEYS = frozenset({'known', 'candidate_worlds', 'answer'})
MAX_RECORD_CHARS = 16_384


def _require(condition, message):
    if not condition:
        raise VerificationError(message)


def _object_keys(value, keys, location):
    _require(type(value) is dict, f'{location} must be an object')
    _require(set(value) == keys, f'{location} has missing or unexpected fields')


def _integer(value, lower, upper, location):
    _require(type(value) is int and lower <= value <= upper,
             f'{location} must be an integer in [{lower}, {upper}]')


def _evidence(value, names, location):
    _require(type(value) is dict, f'{location} must be an object')
    _require(set(value) <= set(names), f'{location} has an unknown fact')
    _require(all(type(observed) is bool for observed in value.values()),
             f'{location} observations must be JSON booleans')


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        _require(key not in value, f'duplicate JSON key: {key}')
        value[key] = item
    return value


def _reject_constant(value):
    raise VerificationError(f'non-finite JSON constant: {value}')


def parse_record(line):
    """Decode one JSON object, rejecting ambiguous keys and non-finite values."""
    _require(len(line) <= MAX_RECORD_CHARS, 'record exceeds size limit')
    try:
        return json.loads(line, object_pairs_hook=_unique_object,
                          parse_constant=_reject_constant)
    except VerificationError:
        raise
    except (ValueError, RecursionError) as exc:
        raise VerificationError(f'invalid JSON record: {exc}') from exc


# Independent graph traversal and bitset expression evaluator.
def graph_dfs(edges, world):
    pending = [0]
    seen = set()
    while pending:
        node = pending.pop()
        if node == 4:
            return True
        if node in seen:
            continue
        seen.add(node)
        pending.extend(target for j, (source, target) in enumerate(edges)
                       if node == source and world >> j & 1)
    return False


def expr_mask(expr):
    if type(expr) is int:
        # Construct the leaf mask independently from the simulator's BITS table.
        return sum(1 << world for world in range(t.WORLDS) if world >> expr & 1)
    op, *args = expr
    if op == 'not':
        return t.ALL ^ expr_mask(args[0])
    if op == 'atleast':
        masks = [expr_mask(arg) for arg in args[1:]]
        return sum(1 << world for world in range(t.WORLDS)
                   if sum((mask >> world) & 1 for mask in masks) >= args[0])
    masks = [expr_mask(arg) for arg in args]
    result = t.ALL if op == 'and' else 0
    for mask in masks:
        if op == 'and':
            result &= mask
        elif op == 'or':
            result |= mask
        elif op == 'xor':
            result ^= mask
        else:
            raise VerificationError(f'unknown Boolean operator: {op}')
    return result


def arithmetic_term(term, x):
    return {
        'one': 1, 'x': x, 'square': x * x, 'parity': x % 2,
        'twox': 2 * x, 'two': 2, 'zero': 0, 'flip': 1 - x % 2,
    }[term]


@lru_cache(None)
def independent_mask(f, v):
    spec = t.spec(f, v)
    if spec['rule'] == 'boolean':
        return expr_mask(spec['expression'])
    if spec['rule'] == 'reachability':
        return sum(1 << world for world in range(t.WORLDS)
                   if graph_dfs(spec['edges'], world))
    _require(spec['rule'] == 'arithmetic_equivalence', 'unknown template rule')
    terms = spec['terms']

    def equivalent(world):
        return all(sum((1 if i < 3 else -1) * ((world >> i) & 1)
                       * arithmetic_term(term, x)
                       for i, term in enumerate(terms)) % 4 == 0
                   for x in range(4))

    return sum(1 << world for world in range(t.WORLDS) if equivalent(world))


@lru_cache(None)
def candidates(f, v, known_items):
    names = t.FAMILIES[f][2]
    worlds = [world for world in range(t.WORLDS)
              if all(bool(world >> names.index(name) & 1) == value
                     for name, value in known_items)]
    labels = {bool(independent_mask(f, v) >> world & 1) for world in worlds}
    return len(worlds), frozenset(labels)


def verify_record(record, episode):
    """Replay one record against its trusted deterministic source episode.

    Return its number of verified inspections. Complete-corpus membership,
    duplicate IDs, and coverage are checked by :func:`verify`.
    """
    _object_keys(record, RECORD_KEYS, 'record')
    f, v, world = episode['family'], episode['variant'], episode['world']
    names = t.FAMILIES[f][2]
    _integer(record['family'], 1, len(t.FAMILIES), 'family')
    _integer(record['variant'], 0, 7, 'variant')
    for field in ('episode_id', 'split', 'template_id', 'terminal_action',
                  'receipt_type', 'receipt_sha256'):
        _require(type(record[field]) is str, f'{field} must be a string')
    _require(record['episode_id'] == episode['episode_id'], 'episode identity mismatch')
    _require(record['split'] == 'train' and record['family'] == f
             and record['variant'] == v and record['template_id'] == f'TT{f:02d}-V{v}',
             'record does not match its training template')
    _require(record['receipt_type'] == 'content_integrity_sha256', 'unknown receipt type')
    _require(type(record['label']) is bool, 'label must be a JSON boolean')
    digest = record['receipt_sha256']
    _require(len(digest) == 64 and all(char in '0123456789abcdef' for char in digest),
             'receipt_sha256 must be a lowercase SHA-256 digest')
    payload = {key: value for key, value in record.items() if key != 'receipt_sha256'}
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False)
    _require(digest == hashlib.sha256(canonical.encode()).hexdigest(), 'receipt hash mismatch')

    _evidence(record['initial_evidence'], names, 'initial_evidence')
    expected_initial = {names[j]: bool(world >> j & 1) for j in range(t.N)
                        if episode['known_mask'] >> j & 1}
    _require(record['initial_evidence'] == expected_initial, 'initial evidence mismatch')
    known = dict(record['initial_evidence'])
    _require(type(record['steps']) is list and len(record['steps']) <= t.N - len(known),
             'steps must be a list within the remaining inspection budget')
    for index, step in enumerate(record['steps']):
        location = f'steps[{index}]'
        _object_keys(step, STEP_KEYS, location)
        _require(step['action'] == 'INSPECT', f'{location} has an invalid action')
        field = step['field']
        _require(type(field) is str and field in names and field not in known,
                 f'{location} must inspect an unrevealed fact')
        _require(type(step['observed']) is bool, f'{location}.observed must be a JSON boolean')
        _integer(step['candidate_worlds_before'], 1, t.WORLDS,
                 f'{location}.candidate_worlds_before')
        count, labels = candidates(f, v, tuple(sorted(known.items())))
        _require(len(labels) > 1, f'{location} inspects after a certified answer')
        _require(count == step['candidate_worlds_before'], f'{location} has an invalid world count')
        _require(step['observed'] is bool(world >> names.index(field) & 1),
                 f'{location} has fabricated evidence')
        known[field] = step['observed']

    certificate = record['certificate']
    _object_keys(certificate, CERTIFICATE_KEYS, 'certificate')
    _evidence(certificate['known'], names, 'certificate.known')
    _integer(certificate['candidate_worlds'], 1, t.WORLDS, 'certificate.candidate_worlds')
    _require(type(certificate['answer']) is bool, 'certificate.answer must be a JSON boolean')
    count, labels = candidates(f, v, tuple(sorted(known.items())))
    label = bool(independent_mask(f, v) >> world & 1)
    _require(labels == {label} and record['label'] is label, 'answer is wrong or evidence is incomplete')
    _require(certificate == {'known': known, 'candidate_worlds': count, 'answer': label},
             'certificate does not match replayed evidence')
    if t.FAMILIES[f][1] == 'authorization':
        action = 'REQUEST_REVIEW' if label else 'ALLOW_IN_SIMULATOR'
    else:
        action = 'YES' if label else 'NO'
    _require(record['terminal_action'] == action, 'terminal action mismatch')
    return len(record['steps'])


def verify(directory):
    template_cases = 0
    for f in t.FAMILIES:
        for v in range(8):
            _require(independent_mask(f, v) == t.label_mask(f, v),
                     f'independent oracle disagreement for TT{f:02d}-V{v}')
            template_cases += t.WORLDS
    expected = {episode['episode_id']: episode for f in t.FAMILIES
                for episode in t.split_episodes(f, 'train')}
    seen = set()
    per_family = Counter()
    steps = 0
    with gzip.open(Path(directory) / 'train_traces.jsonl.gz', 'rt', encoding='utf-8') as stream:
        line_number = 0
        while line := stream.readline(MAX_RECORD_CHARS + 1):
            line_number += 1
            try:
                record = parse_record(line)
                _object_keys(record, RECORD_KEYS, 'record')
                episode_id = record['episode_id']
                _require(type(episode_id) is str and episode_id in expected,
                         'unknown training episode')
                _require(episode_id not in seen, 'duplicate training episode')
                episode = expected[episode_id]
                steps += verify_record(record, episode)
                seen.add(episode_id)
                per_family[episode['family']] += 1
            except VerificationError as exc:
                raise VerificationError(f'line {line_number}: {exc}') from exc
    _require(seen == set(expected),
             f'incomplete training corpus: expected {len(expected)} records, received {len(seen)}')
    return {
        'independently_checked_template_world_pairs': template_cases,
        'verified_train_receipts': len(seen),
        'verified_train_inspection_steps': steps,
        'train_receipts_by_family': dict(per_family),
        'status': 'PASS',
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path, nargs='?', default=Path('results'))
    args = parser.parse_args()
    try:
        # A prior run's success must not survive a failed replay of changed data.
        (args.directory / 'verification.json').unlink(missing_ok=True)
        result = verify(args.directory)
    except (VerificationError, OSError, EOFError, UnicodeError) as exc:
        parser.exit(1, f'TT-01 verification failed: {exc}\n')
    (args.directory / 'verification.json').write_text(
        json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
