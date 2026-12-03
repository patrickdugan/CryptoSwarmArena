"""Exact budget sweep and training support diagnostics for CHS-CTI latent pilot."""
from collections import Counter
from functools import lru_cache
import json

from spiral_ln.chs_cti_latent import (
    ALLOWED, COST, EMPTY, PENALTY, SENSORS, branches, cases, choose, optimal,
    play, posterior, risk,
)


@lru_cache(None)
def measure(policy, regime, e, budget):
    """Expected terminal Brier loss, cost, and per-sensor query counts."""
    i = choose(policy, regime, e, budget)
    if i == -1:
        return risk(posterior(regime, e)), 0., (0.,)*len(SENSORS)
    loss, cost, counts = 0., float(COST[i]), [0.]*len(SENSORS)
    counts[i] = 1.
    for p, nxt in branches(regime, e, i):
        l, c, q = measure(policy, regime, nxt, budget-COST[i])
        loss += p*l
        cost += p*c
        for j, v in enumerate(q):
            counts[j] += p*v
    return loss, cost, tuple(counts)


def sweep():
    out = {}
    for regime in ("base", "shift"):
        rows = []
        for budget in range(sum(COST)+1):
            row = {"budget": budget}
            for policy in ("file_only", "cert_only", "fixed", "greedy", "optimal"):
                loss, cost, counts = measure(policy, regime, EMPTY, budget)
                row[policy] = {"loss": loss, "cost": cost,
                               "objective": loss+PENALTY*cost,
                               "sensor_queries": dict(zip(SENSORS, counts))}
            best = row["optimal"]["objective"]
            assert abs(best-optimal(regime, EMPTY, budget)[0]) < 1e-12
            assert all(best <= row[p]["objective"]+1e-12
                       for p in ("file_only", "cert_only", "fixed", "greedy"))
            row["certificate_gain"] = row["file_only"]["loss"]-row["optimal"]["loss"]
            rows.append(row)
        out[regime] = rows
    return out


def support(n=1024):
    observations, episodes, actions = set(), set(), Counter()
    decisions = 0
    for regime, _, signals in cases("train", n):
        _, _, steps = play("optimal", regime, signals, record=True)
        sequence = []
        for step in steps:
            obs, teach = step["observation"], step["teacher"]
            key = (obs["regime"], tuple(obs["evidence"]), obs["remaining"])
            observations.add(key)
            actions[teach["action"]] += 1
            sequence.append((key, teach["action"]))
            decisions += 1
        episodes.add(tuple(sequence))
    return {"episodes": n, "unique_episodes": len(episodes),
            "decision_rows": decisions, "unique_observations": len(observations),
            "actions": dict(actions)}


def main():
    result = {"budget_sweep": sweep(), "train_support": support()}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
