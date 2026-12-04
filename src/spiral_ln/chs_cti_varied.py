"""Varied calibration teacher for sealed synthetic attribution; no external services."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random

from spiral_ln.chs_cti_budget import measure
from spiral_ln.chs_cti_latent import (
    COST, EMPTY, PENALTY, SENSORS, STATES, likelihood, marginals, optimal,
    play, posterior, weights,
)

SPLIT_SEEDS = {"train": 11001, "dev": 22001, "confirm": 33001}
POLICIES = ("file_only", "cert_only", "fixed", "greedy", "optimal")


def clear_caches():
    # Per-world tables are distinct; retaining every DP state wastes memory.
    for f in (measure, optimal, posterior, weights, likelihood):
        f.cache_clear()


def world(split, index):
    rng = random.Random(SPLIT_SEEDS[split] + 1000003*index)
    base = rng.choice(("base", "shift"))
    table = []
    for i in range(len(SENSORS)):
        strength = rng.uniform(.35, 1.15)
        bias = rng.randint(-110, 110)
        row = []
        for s in STATES:
            p = 500 + strength*(likelihood(base, i, s)-500) + bias
            if split == "confirm" and i in (1, 4):
                # Structural holdout: the confounded channels gain interaction terms.
                a, b = (s[0], s[1]) if i == 1 else (s[1], s[2])
                p += 140 if a == b else -140
            row.append(max(25, min(975, round(p))))
        table.append(tuple(row))
    regime = tuple(table)
    budget = 1 + index % sum(COST)
    state = STATES[rng.randrange(len(STATES))]
    noise = tuple(rng.randrange(1000) for _ in SENSORS)
    signals = tuple(int(u < likelihood(regime, i, state)) for i, u in enumerate(noise))
    return regime, budget, state, signals


def table_id(regime):
    return hashlib.sha256(json.dumps(regime, separators=(",", ":")).encode()).hexdigest()


def export_train(path, n):
    observations, tables, actions = set(), set(), Counter()
    decisions = 0
    with Path(path).open("w", encoding="utf-8") as f:
        for i in range(n):
            regime, budget, _, signals = world("train", i)
            ident = table_id(regime)
            tables.add(ident)
            _, _, steps = play("optimal", regime, signals, record=True, budget=budget)
            for step in steps:
                obs, teacher = step["observation"], step["teacher"]
                observations.add((ident, tuple(obs["evidence"]), obs["remaining"]))
                actions[teacher["action"]] += 1
                decisions += 1
            f.write(json.dumps({"schema": "chs-cti-posterior-v2", "steps": steps},
                               sort_keys=True, allow_nan=False)+"\n")
            clear_caches()
    return {"episodes": n, "distinct_tables": len(tables),
            "decision_rows": decisions, "unique_observations": len(observations),
            "actions": dict(actions)}


def evaluate(split, n):
    sums = {p: Counter() for p in POLICIES}
    tables = set()
    for i in range(n):
        regime, budget, state, signals = world(split, i)
        tables.add(table_id(regime))
        for p in POLICIES:
            loss, cost, _ = measure(p, regime, EMPTY, budget)
            pred, used, _ = play(p, regime, signals, budget=budget)
            m = marginals(pred)
            sums[p]["expected_brier"] += loss
            sums[p]["expected_cost"] += cost
            sums[p]["objective"] += loss + PENALTY*cost
            sums[p]["sample_brier"] += sum((a-b)**2 for a, b in zip(m, state))/3
            sums[p]["sample_cost"] += used
        clear_caches()
    results = {p: {k: v/n for k, v in d.items()} for p, d in sums.items()}
    assert all(results["optimal"]["objective"] <= r["objective"]+1e-12
               for r in results.values())
    return {"cases": n, "distinct_tables": len(tables), "policies": results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--train", type=int, default=512)
    p.add_argument("--eval", type=int, default=128)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if min(a.train, a.eval) < 1:
        p.error("positive case counts required")
    print(json.dumps({"train": export_train(a.output, a.train),
                      "dev": evaluate("dev", a.eval),
                      "confirm": evaluate("confirm", a.eval)},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
