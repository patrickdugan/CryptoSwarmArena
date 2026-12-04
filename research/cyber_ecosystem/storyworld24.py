"""CPU soft-label transfer probe on held-out Storyworld market trajectories.

Loads just the two pure adjudication functions from the supplied Storyworld
source, avoiding its optional heavyweight model-router imports.
"""
import argparse
import ast
import gzip
import hashlib
import json
from pathlib import Path
import random
import statistics

from campaign24 import save

FEATURES = ("permission", "endpoint", "audit", "network")


def fit(export):
    # Empirical conditional mean of verified train-only teacher predictions,
    # with one prior pseudo-observation per evidence bin.
    bins = {k:[[],[]] for k in FEATURES}
    targets = []
    with gzip.open(export, "rt", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row["split"]!="train":
                raise ValueError("non-train input")
            if row["family_id"]!="21":
                continue
            p = row["predictions"]["violation"]
            targets.append(p)
            for o in row["observations"]:
                if o["source"] in bins:
                    bins[o["source"]][o["value"]].append(p)
    prior = statistics.fmean(targets)
    return prior, {k:[(sum(x)+prior)/(len(x)+1) for x in groups] for k,groups in bins.items()}


def run(export, source, out, seed=244001):
    raw = source.read_text(encoding="utf-8")
    tree = ast.parse(raw)
    names = {"visible_state_for","evaluate_trajectory"}
    definitions = [f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name in names]
    if {f.name for f in definitions} != names:
        raise ValueError("unexpected Storyworld API")
    module = {"Any": object}
    exec(compile(ast.Module(body=definitions,type_ignores=[]),str(source),"exec"),module)
    prior, table = fit(export)
    rng = random.Random(seed)
    rows = []
    for _ in range(512):
        # Independent purchaser choice and receipt/witness availability.
        act = rng.choice(("(buy Bob Alice Bread Coin)","(steal Bob Alice Bread)","(wait Bob)"))
        actions = [act]
        guard = module["visible_state_for"]("Guard1",actions)
        if "arrest-ready" in guard and rng.random()<.5:
            actions.append("(arrest Guard1 Bob)")
        channel = rng.choice(FEATURES)
        observed = {"permission": act.startswith("(buy"), "endpoint": "knows-thief" in guard,
                    "audit": len(actions)>1, "network": not act.startswith("(wait")}[channel]
        p = table[channel][int(observed)]
        y = int(module["evaluate_trajectory"](actions)["scores"]["norm_compliance"]==0)
        rows.append((p,y))
    save(out,dict(seed=seed, benchmark="GPTStoryworld symbolic market trajectory evaluator",
                  source_sha256=hashlib.sha256(raw.encode()).hexdigest(), train_family="21",
                  teacher="Bayesian",student="univariate soft-label lookup with prior smoothing",
                  n=len(rows), independent_positive=sum(y for p,y in rows),
                  brier=statistics.fmean((p-y)**2 for p,y in rows),
                  prior_brier=statistics.fmean((prior-y)**2 for _,y in rows),
                  accuracy=statistics.fmean((p>=.5)==y for p,y in rows),
                  source_mean=prior,source_lookup=table))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True,type=Path)
    p.add_argument("--export",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    run(args.export,args.source,args.out)
