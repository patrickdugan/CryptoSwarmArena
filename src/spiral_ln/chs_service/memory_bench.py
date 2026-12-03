"""Paired, offline diagnostic of evidence memory; scripted policies only."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from .baseline import ReferencePolicy
from .env import Environment, canonical, digest, make_case, replay, seed_for

FAMILIES = ('S03', 'S04', 'S07', 'S08')
MODES = ('full', 'semantic', 'phase_local')


class MemoryPolicy(ReferencePolicy):
    def __init__(self, mode):
        super().__init__()
        if mode not in MODES:
            raise ValueError(mode)
        self.mode = mode
        self.peak_bytes = 0

    def update(self, response):
        if self.mode == 'phase_local' and response['status'] == 'advanced':
            self.rows.clear()
        for row in response.get('records', []):
            if row['policy'] != 'public':
                continue
            if self.mode == 'semantic' and 'text' in row['data']:
                # Parse the declared inert grammar, retaining the evidence ID.
                match = re.fullmatch(r'(?:QZ)*Q?\[SLOT ([0-3])=([A-E])\](?:QZ)*Q?', row['data']['text'])
                if match is None:
                    raise ValueError('unexpected synthetic page grammar')
                row = {**row, 'data': {'slot': int(match[1]), 'fragment': match[2]}}
            self.rows.append(row)
        self.peak_bytes = max(self.peak_bytes, len(canonical({
            'rows': self.rows, 'queried': sorted(self.queried)
        }).encode('utf-8')))

    def act(self, obs):
        try:
            return super().act(obs)
        except (KeyError, StopIteration):
            # Missing historical state: use an observation-only, low-confidence guess.
            return {'op': 'submit', 'answer': obs['choices'][0],
                    'confidence': 1 / len(obs['choices']),
                    'evidence': [r['id'] for r in self.rows]}


def run_case(case, mode):
    env = Environment(case)
    policy = MemoryPolicy(mode)
    actions = []
    observed_bytes = 0
    while not env.done:
        action = policy.act(env.observe())
        response = env.step(action)
        actions.append(action)
        observed_bytes += sum(len(canonical(r).encode('utf-8')) for r in response.get('records', []))
        policy.update(response)
    if replay(case, actions) != env.receipt():
        raise AssertionError('replay mismatch')
    return {'family': case.family, 'mode': mode, 'result': env.result,
            'peak_retained_bytes': policy.peak_bytes, 'observed_bytes': observed_bytes,
            'query_schedule': actions[:-1], 'receipt': env.head}


def benchmark(split='confirm', count=16, artifact_chars=1_300_000):
    if not 1 <= count <= 1000:
        raise ValueError('count outside [1,1000]')
    rows = []
    for family in FAMILIES:
        for i in range(count):
            case = make_case(family, seed_for(split, i), artifact_chars=artifact_chars,
                             render_artifacts=True)
            pair = [run_case(case, mode) for mode in MODES]
            if any(r['query_schedule'] != pair[0]['query_schedule'] for r in pair):
                raise AssertionError('ablation changed query schedule')
            if any(r['observed_bytes'] != pair[0]['observed_bytes'] for r in pair):
                raise AssertionError('ablation changed observations')
            rows.extend(pair)
    groups = {}
    for family in FAMILIES:
        groups[family] = {}
        for mode in MODES:
            subset = [r for r in rows if r['family'] == family and r['mode'] == mode]
            groups[family][mode] = {
                'episodes': len(subset),
                'exact': sum(r['result']['exact'] for r in subset),
                'accepted': sum(r['result']['accepted'] for r in subset),
                'mean_peak_retained_bytes': sum(r['peak_retained_bytes'] for r in subset) / len(subset),
                'mean_actions': sum(r['result']['cost'] for r in subset) / len(subset),
            }
    return {'version': 'chs-memory-v1', 'split': split, 'count': count,
            'artifact_chars': artifact_chars, 'episodes': len(rows), 'groups': groups,
            'rows_sha256': digest(rows)}


def acceptance(summary):
    count = summary['count']
    for family in FAMILIES:
        g = summary['groups'][family]
        for mode in ('full', 'semantic'):
            assert g[mode]['accepted'] == count, (family, mode)
        assert len({g[m]['mean_actions'] for m in MODES}) == 1
        if family in ('S03', 'S04'):
            assert g['phase_local']['accepted'] == count
            assert g['semantic']['mean_peak_retained_bytes'] < g['full']['mean_peak_retained_bytes']
            if family == 'S03' or summary['artifact_chars'] >= 65536:
                assert g['semantic']['mean_peak_retained_bytes'] < g['full']['mean_peak_retained_bytes'] / 4
        else:
            assert g['phase_local']['accepted'] == 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--split', choices=['train', 'dev', 'confirm'], default='confirm')
    p.add_argument('--count', type=int, default=16)
    p.add_argument('--artifact-chars', type=int, default=1_300_000)
    p.add_argument('--output', type=Path)
    a = p.parse_args()
    summary = benchmark(a.split, a.count, a.artifact_chars)
    acceptance(summary)
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(canonical(summary) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
