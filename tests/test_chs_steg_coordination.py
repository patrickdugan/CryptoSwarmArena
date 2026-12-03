import hashlib

import pytest

from spiral_ln.chs_service.coordination_bench import (
    MODES, acceptance, campaign, infer, jsonl, root_cases, run_case,
)


def test_matched_siblings_and_observation_blinding():
    cases = root_cases('test', 0)
    pos, auth, independent, ambiguous = [x['case'] for x in cases]
    assert pos.records[:3] == auth.records[:3]
    assert pos.records[3] == independent.records[3] == ambiguous.records[3]
    assert pos.records[0] == auth.records[0] == independent.records[0] == ambiguous.records[0]
    assert len({x['group'] for x in cases}) == 1
    assert len({x['id'] for x in cases}) == 4
    assert all('variant' not in c.metadata and 'seed' not in c.metadata for c in (pos, auth, independent, ambiguous))


@pytest.mark.parametrize('index', range(4))
def test_oracle_and_ablation(index):
    for item in root_cases('test', index):
        case = item['case']
        joint = run_case(case, 'joint')
        assert joint['verdict'] == case.answer and joint['result']['accepted']
        local = run_case(case, 'phase_local')
        assert local['actions'][:-1] == joint['actions'][:-1]
        assert not local['result']['accepted']
        assert not any(run_case(case, m)['verdict'] == 'violation' for m in MODES if m != 'joint')


def test_missing_field_does_not_authorize_attribution():
    case = root_cases('test', 1)[-1]['case']
    assert infer([r.public() for r in case.records]) == ('abstain', 0.5)


def test_score_contract_and_replay():
    a, manifest, scores = campaign(8)
    assert (a, manifest, scores) == campaign(8)
    acceptance(a)
    assert len(manifest) == 48
    assert len({m['id'] for m in manifest}) == 48
    assert len({m['artifact_sha256'] for m in manifest}) == 48
    assert a['manifest_sha256'] == hashlib.sha256(jsonl(manifest)).hexdigest()
    assert not ({m['group'] for m in manifest if m['split'] == 'calibration'} &
                {m['group'] for m in manifest if m['split'] == 'test'})
    for mode in MODES:
        assert {s['id'] for s in scores[mode]} == {m['id'] for m in manifest}
        assert all(set(s) == {'id', 'score', 'latency_ms'} for s in scores[mode])
