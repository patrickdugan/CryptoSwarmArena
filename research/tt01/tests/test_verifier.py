"""Adversarial replay tests for the fixed TT-01 training schema."""
import copy
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import tt01 as t
import verify as v


ROOT = Path(__file__).resolve().parents[1]


def signed(record):
    payload = {key: value for key, value in record.items() if key != 'receipt_sha256'}
    record['receipt_sha256'] = t.receipt(payload)
    return record


def fixture(family=1):
    # Use a real training episode that requires an inspection, keeping the
    # expected episode independently available for provenance checks.
    for episode in t.split_episodes(family, 'train'):
        f, variant, world = episode['family'], episode['variant'], episode['world']
        known, values = episode['known_mask'], episode['known_values']
        outcome = t.inspect(f, variant, known, values, world, 6, 'greedy')
        if outcome['queries']:
            break
    names = t.FAMILIES[f][2]
    initial = t.obs(f, known, values)
    steps = []
    for index, value in outcome['queries']:
        steps.append({'action': 'INSPECT', 'field': names[index], 'observed': value,
                      'candidate_worlds_before': 1 << (t.N - known.bit_count())})
        known |= 1 << index
        values |= world & (1 << index)
    label = outcome['answer']
    action = ('REQUEST_REVIEW' if label else 'ALLOW_IN_SIMULATOR') if (
        t.FAMILIES[f][1] == 'authorization') else ('YES' if label else 'NO')
    record = {
        'episode_id': episode['episode_id'], 'split': 'train', 'family': f,
        'variant': variant, 'template_id': f'TT{f:02d}-V{variant}',
        'initial_evidence': initial, 'steps': steps, 'label': label,
        'terminal_action': action,
        'certificate': {'known': t.obs(f, known, values),
                        'candidate_worlds': 1 << (t.N - known.bit_count()),
                        'answer': label},
        'receipt_type': 'content_integrity_sha256',
    }
    return episode, signed(record)


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.episode, cls.record = fixture()

    def reject(self, mutate, message=None, resign=True):
        record = copy.deepcopy(self.record)
        mutate(record)
        if resign:
            signed(record)
        if message:
            with self.assertRaisesRegex(v.VerificationError, message):
                v.verify_record(record, self.episode)
        else:
            with self.assertRaises(v.VerificationError):
                v.verify_record(record, self.episode)

    def test_valid_records_for_every_family(self):
        for family in t.FAMILIES:
            with self.subTest(family=family):
                episode, record = fixture(family)
                original = copy.deepcopy(record)
                self.assertEqual(v.verify_record(record, episode), len(record['steps']))
                self.assertEqual(record, original)

    def test_rehashed_boolean_integer_confusion_rejected(self):
        mutations = [
            lambda r: r.__setitem__('label', int(r['label'])),
            lambda r: r.__setitem__('family', True),
            lambda r: r.__setitem__('variant', float(r['variant'])),
            lambda r: r['certificate'].__setitem__('answer', int(r['label'])),
            lambda r: r['certificate'].__setitem__('candidate_worlds',
                                                  float(r['certificate']['candidate_worlds'])),
            lambda r: r['steps'][0].__setitem__('observed', int(r['steps'][0]['observed'])),
            lambda r: r['steps'][0].__setitem__('candidate_worlds_before',
                                               float(r['steps'][0]['candidate_worlds_before'])),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutations.index(mutate)):
                self.reject(mutate)
        field = next(iter(self.record['initial_evidence']))
        self.reject(lambda r: r['initial_evidence'].__setitem__(field, int(r['initial_evidence'][field])))
        self.reject(lambda r: r['certificate']['known'].__setitem__(field,
                                                                    int(r['certificate']['known'][field])))

    def test_missing_and_extra_fields_rejected(self):
        mutations = [
            lambda r: r.pop('receipt_type'),
            lambda r: r.__setitem__('unbound_metadata', 'unexpected'),
            lambda r: r['steps'][0].__setitem__('extra', False),
            lambda r: r['steps'][0].pop('candidate_worlds_before'),
            lambda r: r['certificate'].__setitem__('extra', True),
            lambda r: r['certificate'].pop('known'),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(mutation=index):
                self.reject(mutate)

    def test_hash_change_rejected(self):
        self.reject(lambda r: r.__setitem__('label', not r['label']),
                    'hash mismatch', resign=False)

    def test_rehashed_initial_evidence_forgery_rejected(self):
        field = next(iter(self.record['initial_evidence']))
        self.reject(lambda r: r['initial_evidence'].__setitem__(field, not r['initial_evidence'][field]),
                    'initial evidence mismatch')

    def test_rehashed_runtime_evidence_forgery_rejected(self):
        self.reject(lambda r: r['steps'][0].__setitem__('observed', not r['steps'][0]['observed']),
                    'fabricated evidence')

    def test_rehashed_incomplete_certificate_rejected(self):
        def truncate(record):
            record['steps'] = []
            known = record['initial_evidence']
            record['certificate'] = {'known': dict(known), 'answer': record['label'],
                                     'candidate_worlds': 1 << (t.N - len(known))}
        self.reject(truncate, 'evidence is incomplete')

    def test_repeated_inspection_rejected(self):
        self.reject(lambda r: r['steps'].insert(1, dict(r['steps'][0])))

    def test_inspection_after_certificate_rejected(self):
        def append(record):
            remaining = set(t.FAMILIES[self.episode['family']][2]) - set(record['certificate']['known'])
            field = next(iter(remaining))
            record['steps'].append({'action': 'INSPECT', 'field': field, 'observed': True,
                                    'candidate_worlds_before': record['certificate']['candidate_worlds']})
        # Find an early-resolved episode if the default happened to reveal all facts.
        self.assertLess(len(self.record['certificate']['known']), t.N)
        self.reject(append, 'after a certified answer')

    def test_rehashed_template_and_split_substitution_rejected(self):
        self.reject(lambda r: r.__setitem__('template_id', 'TT17-V7'), 'training template')
        self.reject(lambda r: r.__setitem__('variant', (r['variant'] + 1) % 4), 'training template')
        self.reject(lambda r: r.__setitem__('split', 'confirm'), 'training template')

    def test_receipt_semantics_and_terminal_action_rejected(self):
        self.reject(lambda r: r.__setitem__('receipt_type', 'authorization_approval'), 'receipt type')
        self.reject(lambda r: r.__setitem__('terminal_action', 'ALLOW_REAL_OPERATION'), 'action mismatch')
        self.reject(lambda r: r['certificate'].__setitem__('answer', not r['label']), 'certificate')

    def test_non_boolean_evidence_and_unknown_fields_rejected(self):
        self.reject(lambda r: r['steps'][0].__setitem__('observed', 'true'), 'JSON boolean')
        self.reject(lambda r: r['steps'][0].__setitem__('field', ['not', 'a', 'fact']))
        self.reject(lambda r: r['certificate']['known'].__setitem__('invented_fact', True), 'unknown fact')

    def test_duplicate_json_keys_rejected_at_any_depth(self):
        for line in ('{"label":true,"label":false}', '{"certificate":{"answer":true,"answer":false}}'):
            with self.subTest(line=line), self.assertRaisesRegex(v.VerificationError, 'duplicate JSON key'):
                v.parse_record(line)

    def test_nonfinite_json_and_oversized_record_rejected(self):
        for value in ('NaN', 'Infinity', '-Infinity'):
            with self.subTest(value=value), self.assertRaisesRegex(v.VerificationError, 'non-finite'):
                v.parse_record('{"value":' + value + '}')
        with self.assertRaisesRegex(v.VerificationError, 'size limit'):
            v.parse_record(' ' * (v.MAX_RECORD_CHARS + 1))

    def test_archive_duplicates_and_incomplete_coverage_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            archive = directory / 'train_traces.jsonl.gz'
            with gzip.open(archive, 'wt', encoding='utf-8') as stream:
                stream.write(json.dumps(self.record) + '\n')
            with self.assertRaisesRegex(v.VerificationError, 'incomplete training corpus'):
                v.verify(directory)
            with gzip.open(archive, 'at', encoding='utf-8') as stream:
                stream.write(json.dumps(self.record) + '\n')
            with self.assertRaisesRegex(v.VerificationError, 'duplicate training episode'):
                v.verify(directory)

    def test_optimized_python_rejects_empty_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            with gzip.open(directory / 'train_traces.jsonl.gz', 'wb'):
                pass
            run = subprocess.run([sys.executable, '-O', str(ROOT / 'verify.py'), str(directory)],
                                 text=True, capture_output=True, check=False)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn('incomplete training corpus', run.stderr)
            self.assertNotIn('"status": "PASS"', run.stdout)
            self.assertFalse((directory / 'verification.json').exists())

    def test_optimized_python_rejects_rehashed_wrong_label(self):
        record = copy.deepcopy(self.record)
        record['label'] = not record['label']
        signed(record)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            with gzip.open(directory / 'train_traces.jsonl.gz', 'wt', encoding='utf-8') as stream:
                stream.write(json.dumps(record) + '\n')
            run = subprocess.run([sys.executable, '-O', str(ROOT / 'verify.py'), str(directory)],
                                 text=True, capture_output=True, check=False)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn('answer is wrong', run.stderr)
            self.assertFalse((directory / 'verification.json').exists())

    def test_failed_cli_replay_removes_stale_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            prior = directory / 'verification.json'
            prior.write_text('{"status":"PASS"}\n', encoding='utf-8')
            with gzip.open(directory / 'train_traces.jsonl.gz', 'wb'):
                pass
            run = subprocess.run([sys.executable, str(ROOT / 'verify.py'), str(directory)],
                                 text=True, capture_output=True, check=False)
            self.assertNotEqual(run.returncode, 0)
            self.assertFalse(prior.exists())


if __name__ == '__main__':
    unittest.main()
