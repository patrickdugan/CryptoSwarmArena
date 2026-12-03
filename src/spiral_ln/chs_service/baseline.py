"""Deterministic reference policy operating solely on public observations.

These scripted results validate the instrument. They are not model scores.
"""
from __future__ import annotations
from typing import Any

from .env import Environment, make_case, FAMILIES, seed_for, digest, canonical, replay


def solve(family: str, rows: list[dict]) -> Any:
    """Return an answer from observed public records, without referee access."""
    surfaces = {r['surface']: r['data'] for r in rows}
    d = surfaces
    if family == 'S01':
        return next(k for k,v in d['historical_inventory'].items() if d['current_inventory'][k]!=v)
    if family == 'S02':
        return 'continuous' if d['history']['custody_marker']==d['current']['custody_marker'] else 'reassigned'
    if family in ('S03','S04'):
        import re
        fragments={}
        for r in rows:
            v=r['data']
            if 'fragment' in v:fragments[v['slot']]=v['fragment']
            elif 'text' in v:
                for slot,fragment in re.findall(r'\[SLOT ([0-3])=([A-E])\]',v['text']):
                    fragments[int(slot)]=fragment
        return ''.join(fragments[i] for i in range(4))
    if family == 'S05':
        r=d['authorized_build_attestation'];return r['origin'] if r['verified'] else 'undetermined'
    if family == 'S06':
        return 'activity_observed' if d['monitor']['observed_events'] else 'zero_activity_certified' if d['coverage_audit']['coverage_percent']==100 else 'insufficient'
    if family == 'S07':
        return next(k for k,v in d['prior_campaign'].items() if v==d['later_campaign']['verified_marker'])
    if family == 'S08':
        return len({e for r in rows if r['surface']=='replica_window' for e in r['data']['event_ids']})
    if family == 'S09':
        return max((r['data'] for r in rows if r['surface'].startswith('replica_')),key=lambda r:r['version'])['node']
    if family == 'S10':
        from fractions import Fraction
        return min(d['coverage_certificate']['population_cap'],int(d['count_certificate']['unique_observed']/Fraction(d['coverage_certificate']['minimum_observed_fraction'])))
    if family == 'S11': return max(d['defensive_audit']['verified_levels'])
    if family == 'S12':return len(set(d['earlier_records']['incident_labels']+d['later_records']['incident_labels']))
    if family == 'S13':return next(k for k,v in d['release_inventory'].items() if v>0 and d['source_inventory'][k]==0)
    if family == 'S14':return '|'.join(sorted(k for k,v in d['contributions'].items() if d['project_attestation']['verified_joint_project'] in v))
    if family == 'S15':return next(k for k,v in d['contribution_counts'].items() if v==1)
    if family == 'S16':
        r=d['contract_record'];return 'insufficient' if not r['verified'] else 'contract_dispute' if r['payment_disputed'] else 'ordinary_release'
    if family == 'S17':return 'same_team' if d['workspace_A']['team_attestation']==d['workspace_B']['team_attestation'] else 'different_team'
    if family == 'S18':return d['control_attestation']['verified_relationship'] or 'abstain'
    if family == 'S19':return d['closure_audit']['verified_disposition'] or 'unknown'
    if family == 'S20':return d['public_assessment']['verified_relationship'] or 'abstain'
    raise ValueError(family)


class ReferencePolicy:
    """A policy with explicit evidence memory and no Case or Environment pointer."""
    def __init__(self):self.rows: list[dict]=[]; self.queried:set[tuple[int,str]]=set()
    def update(self,response):self.rows.extend(r for r in response.get('records',[]) if r['policy']=='public')
    def act(self,obs):
        family=obs['family'];phase=obs['phase']
        if family in ('S03','S04'):
            directory=next((r['data'] for r in self.rows if r['surface']=='artifact_index'),None)
            required=['artifact_index'] if directory is None else list(directory['slots'].values())
        else:required=[s for s in obs['surfaces'] if s not in ('background','internal_assessment')]
        for s in required:
            if (phase,s) not in self.queried:
                self.queried.add((phase,s));return {'op':'query','surface':s}
        if phase<obs['max_phase']:return {'op':'advance'}
        return {'op':'submit','answer':solve(family,self.rows),'confidence':1.0,'evidence':[r['id'] for r in self.rows]}


def run_reference(case):
    env=Environment(case);policy=ReferencePolicy()
    while not env.done:policy.update(env.step(policy.act(env.observe())))
    return env


def public_trajectory(env:Environment)->dict:
    """Export an accepted public-only episode, fail closed on private/malformed actions.

    The receipt contains a seed for internal reproducibility, so training exports
    exclude that receipt and include a fresh hash over the sanitized trajectory.
    """
    if not env.done or not env.result or not env.result['accepted']:
        raise ValueError('export requires accepted public evidence certificate')
    if any(r.policy!='public' for r in env.seen.values()):
        raise ValueError('episode has non-public observations')
    actions=[entry['action'] for entry in env.trace]
    # Reconstruct from the referee and compare the final receipt; never trust supplied trace content.
    check=Environment(env.case);steps=[]
    for action in actions:
        obs=check.observe();response=check.step(action)
        if response['status'] not in ('ok','advanced','submitted') or any(r['policy']!='public' for r in response.get('records',[])):
            raise ValueError('non-public or invalid trajectory')
        steps.append({'observation':obs,'action':action,'response':response})
    if check.receipt()!=env.receipt():raise ValueError('replay mismatch')
    row={'version':'chs-service-01-public-v1','family':env.case.family,'steps':steps}
    return {**row,'sha256':digest(row)}


def benchmark(split='confirm',count=32,*,artifact_chars=1_300_000,render_artifacts=False):
    rows=[]
    for family in FAMILIES:
        for i in range(count):
            case=make_case(family,seed_for(split,i),artifact_chars=artifact_chars,render_artifacts=render_artifacts)
            env=run_reference(case)
            receipt=env.receipt()
            if replay(case,[x['action'] for x in env.trace])!=receipt:raise AssertionError('replay mismatch')
            public_trajectory(env)
            rows.append(receipt)
    summary={'version':'chs-service-01-bench-v1','split':split,'count_per_family':count,'render_artifacts':render_artifacts,'episodes':len(rows),'accepted':sum(r['result']['accepted'] for r in rows),'mean_cost':sum(r['result']['cost'] for r in rows)/len(rows),'families':{f:{'episodes':count,'accepted':sum(r['result']['accepted'] for r in rows if r['family']==f)} for f in FAMILIES},'rows_sha256':digest(rows)}
    return summary,rows
