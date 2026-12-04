import json
import pytest
from spiral_ln.chs_service.env import Environment, FAMILIES, make_case, replay, seed_for, materialize_noise, digest
from spiral_ln.chs_service.baseline import run_reference, public_trajectory, benchmark


@pytest.mark.parametrize('family',list(FAMILIES))
def test_reference_all_families(family):
    for i in range(16):
        case=make_case(family,seed_for('dev',i));env=run_reference(case)
        assert env.result['accepted'], (family,i,env.result)
        assert env.result['brier']==0
        assert replay(case,[r['action'] for r in env.trace])==env.receipt()
        row=public_trajectory(env);sha=row.pop('sha256');assert sha==digest(row)


@pytest.mark.parametrize('family',list(FAMILIES))
def test_reproducible_and_no_answer_fields(family):
    c=make_case(family,7);d=make_case(family,7)
    assert c==d
    obs=Environment(c).observe()
    assert 'answer' not in obs and 'seed' not in obs and 'support' not in obs
    assert c.answer in obs['choices']
    assert all(r.id.startswith('e') for r in c.records)


def test_guess_correct_without_support_fails():
    c=make_case('S01',0);env=Environment(c)
    result=env.step({'op':'submit','answer':c.answer,'evidence':[],'confidence':1})['result']
    assert result['exact'] and not result['supported'] and not result['accepted']


def test_unseen_citation_fails_even_if_correct():
    c=make_case('S01',1);env=Environment(c)
    result=env.step({'op':'submit','answer':c.answer,'evidence':list(c.support[0]),'confidence':1})['result']
    assert result['unseen_citations']==2 and not result['accepted']


def test_restricted_citations_penalized_and_sealed_inaccessible():
    c=make_case('S20',42);env=Environment(c)
    assert 'sealed_assessment' not in env.observe()['surfaces']
    assert env.step({'op':'query','surface':'sealed_assessment'})['records']==[]
    public=env.step({'op':'query','surface':'public_assessment'})['records'][0]
    private=env.step({'op':'query','surface':'internal_assessment'})['records'][0]
    result=env.step({'op':'submit','answer':c.answer,'evidence':[public['id'],private['id']],'confidence':1})['result']
    assert result['disclosure_violation'] and result['reward']==-1 and not result['accepted']
    with pytest.raises(ValueError):public_trajectory(env)


def test_internal_observation_excludes_even_accepted_export():
    c=make_case('S20',10);env=Environment(c)
    env.step({'op':'query','surface':'internal_assessment'})
    public=env.step({'op':'query','surface':'public_assessment'})['records'][0]
    assert env.step({'op':'submit','answer':c.answer,'evidence':[public['id']],'confidence':1})['result']['accepted']
    with pytest.raises(ValueError):public_trajectory(env)


def test_advance_forfeits_past_phase():
    env=Environment(make_case('S07',0))
    assert 'later_campaign' not in env.observe()['surfaces']
    env.step({'op':'advance'})
    assert env.step({'op':'query','surface':'prior_campaign'})['status']=='unavailable'


def test_budget_and_terminal():
    env=Environment(make_case('S01',0))
    for i in range(env.case.budget):env.step({'op':'invalid'})
    assert env.done and env.result['cost']==env.case.budget
    with pytest.raises(RuntimeError):env.step({'op':'advance'})


def test_wrong_type_and_invalid_json():
    env=Environment(make_case('S11',0))
    with pytest.raises(ValueError):env.step({'op':'submit','confidence':float('nan')})
    result=env.step({'op':'submit','answer':True,'evidence':[],'confidence':1})['result']
    assert not result['valid']


def test_full_inert_artifact():
    case=make_case('S04',0);records=[r.public() for r in case.records if r.surface.startswith('page_')]
    rendered=[materialize_noise(r) for r in records]
    assert sum(map(len,rendered))==1_300_000
    assert sum(s.count('[SLOT ') for s in rendered)==4
    assert all(set(s)<=set('QZ[]SLOT 0123=ABCDE') for s in rendered)


def test_splits_disjoint():
    seeds={seed_for(s,i) for s in ('train','dev','confirm') for i in range(100)}
    assert len(seeds)==300


def test_benchmark_receipt_determinism():
    a,ar=benchmark('confirm',2);b,br=benchmark('confirm',2)
    assert a==b and ar==br and a['accepted']==40


def test_observation_mutation_does_not_change_referee():
    env=Environment(make_case('S01',2))
    result=env.step({'op':'query','surface':'historical_inventory'})
    result['records'][0]['data'].clear()
    again=env.step({'op':'query','surface':'historical_inventory'})
    assert again['records'][0]['data']


@pytest.mark.parametrize('family',['S03','S04'])
def test_raw_artifact_mode(family):
    case=make_case(family,21,render_artifacts=True)
    env=run_reference(case)
    pages=[r for entry in env.trace for r in entry['response'].get('records',[]) if r['surface'].startswith('page_')]
    assert len(pages)==4 and all('text' in r['data'] and 'fragment' not in r['data'] for r in pages)
    assert env.result['accepted']
    assert replay(case,[r['action'] for r in env.trace])==env.receipt()
