"""Finite Bayesian defensive attribution gym. All signals and entities are invented."""
import argparse
from functools import lru_cache
from itertools import product
import json
import math
from pathlib import Path
import random

STATES = tuple(product((0, 1), repeat=3))
FACTORS = ("developer_shared", "broker_shared", "malicious")
SENSORS = ("file_metadata", "publisher", "lineage_review", "signing_review",
           "revocation", "behavior_review")
COST = (1, 1, 2, 2, 1, 2)
BUDGET = 4
EMPTY = (-1,) * len(SENSORS)
SPLITS = {"train": (1000, "base"), "dev": (2000, "base"),
          "confirm": (3000, "shift")}
POLICIES = ("prior", "file_only", "cert_only", "fixed", "greedy", "optimal")
ALLOWED = {"file_only": (0, 2, 5), "cert_only": (1, 3, 4)}
# Joint likelihoods include confounding: publisher can indicate either role;
# revocation is an imperfect signal of broker association and file behavior.
@lru_cache(None)
def likelihood(regime, i, state):
    if isinstance(regime, tuple):
        return regime[i][STATES.index(state)]
    d, b, m = state
    probs = (180 + 640*d, 120 + 300*d + 300*b,
             80 + 840*d, 80 + 840*b, 100 + 300*b + 350*m,
             60 + 880*m)
    if regime == "shift":
        probs = (350 + 300*d, 240 + 100*d + 400*b,
                 150 + 700*d, 170 + 660*b, 220 + 420*b + 120*m,
                 160 + 680*m)
    elif regime != "base":
        raise ValueError("unknown regime")
    return probs[i]


@lru_cache(None)
def weights(regime, evidence):
    out = []
    for s in STATES:
        w = 1
        for i, x in enumerate(evidence):
            if x != -1:
                p = likelihood(regime, i, s)
                w *= p if x else 1000-p
        out.append(w)
    return tuple(out)


@lru_cache(None)
def posterior(regime, evidence):
    w = weights(regime, evidence)
    z = sum(w)
    return tuple(x/z for x in w)


def marginals(p):
    return tuple(sum(w*s[j] for w, s in zip(p, STATES)) for j in range(3))


def risk(p):
    return sum(x*(1-x) for x in marginals(p))/3


def observe(e, i, x):
    return e[:i] + (x,) + e[i+1:]


def available(e, budget, allowed=tuple(range(len(SENSORS)))):
    return tuple(i for i in allowed if e[i] == -1 and COST[i] <= budget)


def branches(regime, e, i):
    w = weights(regime, e)
    z = sum(w)*1000
    p = sum(a*likelihood(regime, i, s) for a, s in zip(w, STATES))/z
    return ((1-p, observe(e, i, 0)), (p, observe(e, i, 1)))


# Optimize terminal mean marginal Brier risk + a fixed query-cost penalty.
# There is no reward for falsely asserting attribution.
PENALTY = 0.006


@lru_cache(None)
def optimal(regime, e, budget, allowed=tuple(range(len(SENSORS)))):
    best = (risk(posterior(regime, e)), -1)
    for i in available(e, budget, allowed):
        v = PENALTY*COST[i] + sum(p*optimal(regime, nxt, budget-COST[i], allowed)[0]
                                  for p, nxt in branches(regime, e, i))
        if v < best[0]-1e-12:
            best = (v, i)
    return best


def choose(policy, regime, e, budget):
    allowed = ALLOWED.get(policy, tuple(range(len(SENSORS))))
    choices = available(e, budget, allowed)
    if policy == "prior" or not choices:
        return -1
    if policy == "fixed":
        return choices[0]
    if policy in ("optimal", "file_only", "cert_only"):
        return optimal(regime, e, budget, allowed)[1]
    if policy == "greedy":
        now = risk(posterior(regime, e))
        gains = [(now-sum(p*risk(posterior(regime, nxt))
                          for p, nxt in branches(regime, e, i)))/COST[i]
                 for i in choices]
        j = max(range(len(choices)), key=lambda j: gains[j])
        return choices[j] if gains[j] > PENALTY else -1
    raise ValueError("unknown policy")


class Episode:
    """Harness-side state. Expose only public() and validated query replies."""
    def __init__(self, regime, signals, budget=BUDGET):
        self.regime, self._signals = regime, signals
        self.evidence, self.remaining = EMPTY, budget

    def public(self):
        return {"regime": self.regime if isinstance(self.regime, str) else "custom", "factors": FACTORS, "sensors": SENSORS,
                "costs": COST, "remaining": self.remaining,
                "evidence": self.evidence, "unknown": -1,
                "states": STATES, "prior": [1/8]*8,
                "positive_per_1000": [[likelihood(self.regime, i, s) for s in STATES]
                                      for i in range(len(SENSORS))]}

    def query(self, i):
        if type(i) is not int or i not in available(self.evidence, self.remaining):
            raise ValueError("invalid, duplicate, or over-budget query")
        x = self._signals[i]
        self.evidence = observe(self.evidence, i, x)
        self.remaining -= COST[i]
        return x


def cases(split, n):
    seed, regime = SPLITS[split]
    rng = random.Random(seed)
    # Independent cases; uniform prior by construction, balanced when n is a multiple of 8.
    order = []
    while len(order) < n:
        batch = list(STATES)
        rng.shuffle(batch)
        order.extend(batch)
    for state in order[:n]:
        u = tuple(rng.randrange(1000) for _ in SENSORS)
        yield regime, state, tuple(int(x < likelihood(regime, i, state))
                                   for i, x in enumerate(u))


def play(policy, regime, signals, record=False, budget=BUDGET):
    ep = Episode(regime, signals, budget)
    steps = []
    while True:
        i = choose(policy, regime, ep.evidence, ep.remaining)
        if record:
            steps.append({"observation": ep.public(), "teacher": {
                "action": "stop" if i == -1 else SENSORS[i],
                "posterior": posterior(regime, ep.evidence)}})
        if i == -1:
            break
        ep.query(i)
    return posterior(regime, ep.evidence), budget-ep.remaining, steps


def evaluate(split, n):
    rows = list(cases(split, n))
    out = {}
    for policy in POLICIES:
        brier = logloss = cost = hit = false_block = benign = 0
        for regime, state, signals in rows:
            p, c, _ = play(policy, regime, signals)
            m = marginals(p)
            brier += sum((a-b)**2 for a, b in zip(m, state))/3
            logloss -= math.log(p[STATES.index(state)])
            cost += c
            hit += sum(int((x >= .5) == bool(y)) for x, y in zip(m, state))/3
            benign += 1-state[2]
            false_block += int(state[2] == 0 and m[2] >= .9)
        out[policy] = {"brier": brier/n, "joint_nll": logloss/n,
                       "factor_accuracy": hit/n, "mean_cost": cost/n,
                       "cost_adjusted_brier": (brier+PENALTY*cost)/n,
                       "benign_false_block_rate": false_block/max(1, benign)}
    return out


def export_train(path, n):
    with Path(path).open("w", encoding="utf-8") as f:
        for regime, _, signals in cases("train", n):
            _, _, steps = play("optimal", regime, signals, record=True)
            f.write(json.dumps({"schema": "chs-cti-posterior-v1", "steps": steps},
                               sort_keys=True, allow_nan=False)+"\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cases", type=int, default=1024)
    p.add_argument("--export-train", type=Path)
    args = p.parse_args()
    if args.cases < 8 or args.cases % 8:
        p.error("cases must be a positive multiple of 8")
    if args.export_train:
        export_train(args.export_train, args.cases)
    result = {s: evaluate(s, args.cases) for s in ("dev", "confirm")}
    result["exact_policy_objective"] = {
        r: optimal(r, EMPTY, BUDGET)[0] for r in ("base", "shift")}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
