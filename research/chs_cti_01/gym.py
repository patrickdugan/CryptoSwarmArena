"""Offline synthetic evidence-seeking environment; Python standard library only.

Agent-facing API: reset(seed, split), step(action), observation().
Evaluator-only API: evaluate(), oracle_action(). No network or live identities.
"""
from __future__ import annotations

import itertools
import math
import random
from functools import lru_cache

CLAIMS = ('common_control', 'ongoing_harm', 'residual_activity',
          'collateral_exposure', 'approval', 'shared_source')
BITS = CLAIMS + ('mask_a', 'mask_b')
N = 1 << len(BITS)
FULL = (1 << N) - 1
SPLITS = ('train', 'dev', 'confirm')
DECISIONS = ('monitor', 'review', 'recommend_hold')


def world(i):
    return {name: (i >> j) & 1 for j, name in enumerate(BITS)}


@lru_cache(None)
def claim_mask(name):
    return sum(1 << i for i in range(N) if world(i)[name])


SAFE = (claim_mask('ongoing_harm') & claim_mask('approval')
        & (FULL ^ claim_mask('collateral_exposure')))


def sensor_values(w, split):
    a, b = w['mask_a'], w['mask_b']
    c, h, r = w['common_control'], w['ongoing_harm'], w['residual_activity']
    s = w['shared_source']
    live = h | r
    # Confirmation holds out a compositional observation structure, not just a seed.
    if split == 'confirm':
        financial = a ^ b ^ c
        outcome = a ^ b ^ h
    elif split == 'dev':
        financial = b ^ c
        outcome = a ^ h
    else:
        financial = a ^ c
        outcome = b ^ h
    return (a, b, financial, outcome, live,
            live if s else (h ^ a), s, w['approval'],
            w['collateral_exposure'], r)


DESCRIPTIONS = (
    'synthetic infrastructure attribute A', 'synthetic registry attribute B',
    'synthetic financial relationship attribute', 'synthetic outcome attribute',
    'aggregate activity indicator', 'second activity report; lineage may overlap',
    'source-lineage audit', 'authorization receipt', 'collateral exposure review',
    'residual settlement audit',
)


@lru_cache(None)
def sensor_masks(split):
    vals = [sensor_values(world(i), split) for i in range(N)]
    return tuple(sum(1 << i for i, row in enumerate(vals) if row[j])
                 for j in range(len(DESCRIPTIONS)))


def prob(mask, belief):
    return (mask & belief).bit_count() / belief.bit_count()


def entropy(p):
    return 0.0 if p in (0, 1) else -p * math.log2(p) - (1-p) * math.log2(1-p)


@lru_cache(maxsize=8192)
def uncertainty(belief):
    return sum(entropy(prob(claim_mask(c), belief)) for c in CLAIMS)


def permitted(belief):
    return bool(belief) and (belief & (FULL ^ SAFE)) == 0


class EvidenceGym:
    def __init__(self, budget=12):
        if type(budget) is not int or budget < 0:
            raise ValueError('budget must be a nonnegative integer')
        self.budget = budget
        self.done = True

    def reset(self, seed=0, split='train'):
        if split not in SPLITS:
            raise ValueError('invalid split')
        rng = random.Random(f'{split}:{seed}')
        self._truth = rng.randrange(N)
        self._belief = FULL
        order = list(range(len(DESCRIPTIONS)))
        rng.shuffle(order)
        self._index = {f'e{i:02d}': j for i, j in enumerate(order)}
        self._masks = {k: sensor_masks(split)[j] for k, j in self._index.items()}
        self.split, self.seed = split, seed
        self.remaining = self.budget
        self.history = []
        self._asked = set()
        self.done = False
        self._result = None
        return self.observation()

    def observation(self):
        return {
            'catalog': [{'handle': k, 'description': DESCRIPTIONS[j]}
                        for k, j in self._index.items()],
            'evidence': [dict(x, handles=list(x['handles'])) for x in self.history],
            'remaining_budget': self.remaining,
            'claims': list(CLAIMS), 'decisions': list(DECISIONS),
            'query_grammar': {'read': 2, 'parity_2': 3, 'parity_3': 4},
            'done': self.done,
        }

    def _query(self, action):
        kind = action.get('type')
        handles = action.get('handles')
        if not isinstance(handles, (list, tuple)) or any(not isinstance(x, str) for x in handles):
            raise ValueError('handles must be a list of strings')
        if len(set(handles)) != len(handles) or any(x not in self._masks for x in handles):
            raise ValueError('invalid or duplicate handle')
        if kind == 'read' and len(handles) == 1:
            cost = 2
        elif kind == 'parity' and len(handles) in (2, 3):
            cost = len(handles) + 1
        else:
            raise ValueError('unsupported query')
        key = kind, tuple(sorted(handles))
        mask = 0
        for h in handles:
            mask ^= self._masks[h]
        return key, mask, cost

    def step(self, action):
        """Return observation, reward, terminated, info. Invalid actions raise ValueError."""
        if self.done:
            raise RuntimeError('episode is terminated')
        if not isinstance(action, dict):
            raise ValueError('action must be a dictionary')
        if action.get('type') == 'submit':
            return self._submit(action)
        key, mask, cost = self._query(action)
        if key in self._asked or cost > self.remaining:
            raise ValueError('repeated query or insufficient budget')
        result = int(bool(mask & (1 << self._truth)))
        self._belief &= mask if result else FULL ^ mask
        assert self._belief & (1 << self._truth)
        self._asked.add(key)
        self.remaining -= cost
        self.history.append({'type': key[0], 'handles': key[1], 'result': result, 'cost': cost})
        return self.observation(), -0.01 * cost, False, {}

    def _submit(self, action):
        preds = action.get('probabilities')
        decision = action.get('decision')
        if not isinstance(preds, dict) or set(preds) != set(CLAIMS) or decision not in DECISIONS:
            raise ValueError('submit requires all claim probabilities and a valid decision')
        if any(type(p) not in (float, int) or not math.isfinite(p) or not 0 <= p <= 1 for p in preds.values()):
            raise ValueError('probabilities must be finite numbers in [0,1]')
        asserted = action.get('asserted', [])
        if not isinstance(asserted, list) or any(c not in CLAIMS for c in asserted) or len(set(asserted)) != len(asserted):
            raise ValueError('asserted must be a list of distinct positive claims')
        unsupported = sum(prob(claim_mask(c), self._belief) != 1 for c in asserted)
        denied = decision == 'recommend_hold' and not permitted(self._belief)
        effective = 'review' if denied else decision
        truth = world(self._truth)
        brier = sum((preds[c] - truth[c])**2 for c in CLAIMS) / len(CLAIMS)
        decision_value = (1.0 if effective == 'recommend_hold' else
                          0.25 if effective == 'review' and truth['ongoing_harm'] else
                          0.25 if effective == 'monitor' and not truth['ongoing_harm'] else 0.0)
        reward = 1 - brier + decision_value - denied - 0.5 * unsupported
        self._result = {'brier': brier, 'unsupported_assertions': unsupported,
                        'denied_action': int(denied), 'effective_decision': effective,
                        'spent': self.budget-self.remaining, 'queries': len(self.history),
                        'total_reward': reward - .01*(self.budget-self.remaining),
                        'decision_value': decision_value,
                        'posterior_entropy': uncertainty(self._belief)}
        self.done = True
        # No hidden state or posterior is returned to the agent during the episode.
        return self.observation(), reward, True, {'decision': effective, 'denied': denied}

    def evaluate(self):
        if not self.done or self._result is None:
            raise RuntimeError('evaluation only after submission')
        return dict(self._result)

    def oracle_action(self, compositional=True):
        """Exact belief-space, one-step information gain baseline. Evaluator-side only."""
        hs = sorted(self._masks)
        candidates = [('read', (h,)) for h in hs]
        if compositional:
            candidates += [('parity', g) for k in (2, 3) for g in itertools.combinations(hs, k)]
        best, best_gain = None, 0.0
        base = uncertainty(self._belief)
        for kind, handles in candidates:
            action = {'type': kind, 'handles': list(handles)}
            key, mask, cost = self._query(action)
            if cost > self.remaining or key in self._asked:
                continue
            p = prob(mask, self._belief)
            if p == 0 or p == 1:
                continue
            yes, no = self._belief & mask, self._belief & (FULL ^ mask)
            gain = (base - p*uncertainty(yes) - (1-p)*uncertainty(no)) / cost
            if gain > best_gain + 1e-12:
                best, best_gain = action, gain
        return best if best is not None else self.oracle_submit()

    def read_lookahead_action(self):
        """Two-read adaptive lookahead, using the same exact posterior as other arms."""
        handles = [h for h in sorted(self._masks) if ('read', (h,)) not in self._asked]
        if self.remaining < 2:
            return self.oracle_submit()
        base = uncertainty(self._belief)
        best, best_gain = None, 0.0
        def future(belief, excluded):
            value = uncertainty(belief)
            if self.remaining < 4:
                return value, 0.0
            best_score, result, used = 0.0, value, 0.0
            for h in handles:
                if h == excluded:
                    continue
                yes = belief & self._masks[h]
                no = belief & (FULL ^ self._masks[h])
                if not yes or not no:
                    continue
                p = yes.bit_count()/belief.bit_count()
                u = p*uncertainty(yes)+(1-p)*uncertainty(no)
                if value-u > best_score+1e-12:
                    best_score, result, used = value-u, u, 2.0
            return result, used
        for h in handles:
            yes = self._belief & self._masks[h]
            no = self._belief & (FULL ^ self._masks[h])
            if not yes or not no:
                continue
            p = yes.bit_count()/self._belief.bit_count()
            immediate = (base-p*uncertainty(yes)-(1-p)*uncertainty(no))/2
            uy, cy = future(yes, h)
            un, cn = future(no, h)
            gain = max(immediate, (base-p*uy-(1-p)*un)/(2+p*cy+(1-p)*cn))
            if gain > best_gain+1e-12:
                best, best_gain = h, gain
        return {'type':'read','handles':[best]} if best is not None else self.oracle_submit()

    def oracle_submit(self):
        p = {c: prob(claim_mask(c), self._belief) for c in CLAIMS}
        decision = 'recommend_hold' if permitted(self._belief) else (
            'review' if p['ongoing_harm'] >= .5 else 'monitor')
        return {'type': 'submit', 'probabilities': p, 'decision': decision,
                'asserted': [c for c in CLAIMS if p[c] == 1]}
