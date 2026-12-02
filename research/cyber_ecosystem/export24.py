"""Create or independently replay the train-only GDK curation input."""
import argparse
from functools import lru_cache
import gzip
import hashlib
import json
import math
from pathlib import Path

import eval as pilot
from campaign24 import DESIGN, peak_bytes, roots, save, symbolic
from graphs24 import canon, digest, verify, world_for


@lru_cache(maxsize=65536)
def enumerate_posterior(style, labels, seen):
    masses = []
    for state, prior in zip(pilot.STATES, pilot.prior(style)):
        factors = [pilot.prob(state,s,style) if v else 1-pilot.prob(state,s,style) for s,v in seen]
        masses.append(prior*math.prod(factors))
    return tuple(sum(m for state,m in zip(pilot.STATES,masses) if pilot.target(state,k))/sum(masses)
                 for k in labels)


def one(train_key, family, index):
    root = digest([train_key,family,"distillation",index])
    w = world_for("train",family,root)
    seat, pred = symbolic(w,"greedy")
    verify(w,seat.trace.entries,seat.trace.head,seat.budget,seat.spent)
    origins = tuple(sorted({pilot.CANON[s]:v for s,v in seat.obs.items()}.items()))
    independent = enumerate_posterior(w.style,w.labels,origins)
    if any(abs(p-q)>1e-12 for p,q in zip(pred,independent)):
        raise ValueError("independent conditional enumeration disagrees")
    steps = [e["event"]["source"] for e in seat.trace.entries if e["event"]["cost"]]
    return dict(root=w.root, split="train", family_id=family, index=index, teacher="simulator_bayesian",
                training_ready=False, evidence_acquisition=steps, labels=w.labels,
                predictions=dict(zip(w.labels,pred)), observations=seat.view()["observations"],
                budget=seat.budget, cost=seat.spent, verifier_head=seat.trace.head,
                receipts=seat.trace.entries,
                summary=f"Acquired {', '.join(steps)} by expected information gain. "
                        f"Conditioned on {len(origins)} distinct evidence origins.")


def run(private, cpu, out, n):
    if not 0<n<=DESIGN["max_train_trajectories"]:
        raise ValueError("invalid export count")
    keys = roots(private)
    freeze = json.loads((cpu/"freeze.json").read_text())
    if freeze["split_commitments"]!={k:digest(v) for k,v in keys.items()}:
        raise ValueError("steward/qualification mismatch")
    report = json.loads((cpu/"metrics.json").read_text())
    dev = {(r["family"],r["arm"]):r for r in report["rows"] if r["split"]=="dev"}
    for family in DESIGN["primary_families"]:
        greedy,fixed = (dev[family,arm] for arm in ("greedy","fixed"))
        if (report["mode"] != "symbolic" or greedy["n"] != DESIGN["dev_per_family"]
            or greedy["sums"]["valid"] != greedy["n"] or greedy["sums"]["cost"]!=fixed["sums"]["cost"]
            or greedy["sums"]["brier"]>=fixed["sums"]["brier"]):
            raise ValueError("symbolic teacher did not qualify on development")
    held = {digest(digest([keys[split],f,r,i])) for split in ("dev","confirm") for f in pilot.FAMILIES
            for r in range(1 if split=="dev" else DESIGN["confirm_repetitions"])
            for i in range(DESIGN["dev_per_family"] if split=="dev" else DESIGN["confirm_per_family_per_rep"])}
    used=set()
    families=tuple(pilot.FAMILIES)
    out.mkdir(parents=True,exist_ok=False)
    path=out/"trajectories.jsonl"
    with path.open("x",encoding="utf-8",newline="\n") as stream:
        for i in range(n):
            row=one(keys["train"],families[i%len(families)],i//len(families))
            if row["root"] in held or row["root"] in used:
                raise ValueError("split collision")
            used.add(row["root"])
            stream.write(canon(row)+"\n")
    receipt=dict(schema="GDK curate JSONL",teacher="simulator_bayesian",rows=n,
                 train_seed=keys["train"],unique_train_roots=len(used),heldout_roots_checked=len(held),
                 split_collisions=0,independently_replayed=n,peak_rss_bytes=peak_bytes(),
                 source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                 teacher_quality="paired development Brier improved at equal cost in both primary families",
                 inkling_rows=0)
    save(out/"manifest.json",receipt)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--private",required=True,type=Path)
    p.add_argument("--cpu",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--n",type=int,default=24576)
    args=p.parse_args()
    run(args.private,args.cpu,args.out,args.n)
