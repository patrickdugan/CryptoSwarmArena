"""24B defensive calibration: development-only threshold envelope; offline only."""
import argparse
import collections
import itertools
import json
import math
import random
from pathlib import Path

import eval as e
from rare_event import SOURCES, measure, wilson

# Frozen design: a conservative point-risk target and several synthetic regimes.
ALPHA = 0.001
DEV_TARGET = 0.00075
DEV = (('base', 'drift', .03, 2.4), ('shift1', 'drift', .20, 2.2),
       ('shift2', 'novel', .25, 2.0))
CONFIRM = (('held1', 'novel', .12, 2.1), ('held2', 'novel', .18, 2.15),
           ('held3', 'drift', .22, 2.05))
ARMS = {'policy': ('permission',), 'joint': SOURCES}


def simulate(regime, n, seed, split):
    name, style, mu0, mu1 = regime
    rng = random.Random(f'24b:{seed}:{split}:{name}')
    states = rng.choices(e.STATES, weights=e.prior(style, True), k=n)
    probs = {s: tuple(e.prob(s, k, style) for k in SOURCES) for s in e.STATES}
    scorer = {}
    for bits in itertools.product((0, 1), repeat=len(SOURCES)):
        obs = dict(zip(SOURCES, bits))
        for arm, keys in ARMS.items():
            w = e.posterior('standard', {k: obs[k] for k in keys}, True)
            scorer[bits, arm] = (e.predict(w, ('violation',))[0],
                                 sum(w[i] for i, s in enumerate(e.STATES) if not s[0]))
    scores = {a: collections.defaultdict(lambda: [0, 0]) for a in ARMS}
    for state in states:
        bits = tuple(int(rng.random() < p) for p in probs[state])
        label = e.target(state, 'violation')
        z = rng.gauss(mu0 if state[0] else mu1, 1)
        ratio = math.exp(2.5*z - 3.125)
        for arm in ARMS:
            pv, pa0 = scorer[bits, arm]
            score = pv*ratio/(pa0*ratio+1-pa0)
            scores[arm][score][label] += 1
    return scores


def threshold(counts, target=DEV_TARGET):
    """Highest-recall threshold under a point and Wilson upper dev constraint."""
    negatives = sum(v[0] for v in counts.values())
    if not negatives or not counts:
        raise ValueError('negative support required')
    fp, cut = 0, math.nextafter(1., math.inf)
    # A threshold above 1 means no alerts, even on future probabilities.
    if wilson(0, negatives)[1] > ALPHA:
        return math.nextafter(1., math.inf)
    for score, (n0, _) in sorted(counts.items(), reverse=True):
        k = fp + n0
        if k > target*negatives or wilson(k, negatives)[1] > ALPHA:
            break
        cut, fp = score, k
    return cut


def run(n, seed, out):
    # Thresholds are determined entirely before confirm generation begins.
    development = {a: [] for a in ARMS}
    dev_metrics = {}
    for regime in DEV:
        scores = simulate(regime, n, seed, 'dev')
        for arm in ARMS:
            development[arm].append(threshold(scores[arm]))
        dev_metrics[regime[0]] = {a: measure(scores[a], development[a][-1]) for a in ARMS}
    frozen = {a: max(v) for a, v in development.items()}
    out.mkdir(parents=True, exist_ok=True)
    freeze = dict(seed=seed, n=n, alpha=ALPHA, dev_target=DEV_TARGET,
                  development=DEV, confirm=CONFIRM, thresholds=frozen,
                  per_dev_threshold=development, per_dev_local_metrics=dev_metrics)
    (out/'freeze.json').write_text(json.dumps(freeze, indent=2)+'\n')
    results = {}
    for regime in CONFIRM:
        scores = simulate(regime, n, seed, 'confirm')
        results[regime[0]] = {a: measure(scores[a], frozen[a]) for a in ARMS}
    gates = {a: all(r[a]['fp']+r[a]['tn'] >= 200000 and
                    r[a]['tp']+r[a]['fn'] >= 100 and
                    r[a]['fpr_wilson95'][1] <= ALPHA for r in results.values())
             for a in ARMS}
    report = dict(freeze=freeze, evaluation=results, qualified=gates,
                  limitations='Public synthetic regimes and seed, independent draws only; marginal Wilson intervals, no simultaneous coverage claim; no model, real-world or blind structural qualification.')
    (out/'qualification.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--n', type=int, default=220000)
    p.add_argument('--seed', type=int, default=241202)
    p.add_argument('--out', type=Path, default=Path('results/24b'))
    a = p.parse_args()
    print(json.dumps(run(a.n, a.seed, a.out), indent=2))
