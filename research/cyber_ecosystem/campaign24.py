"""Paired graph experiment. Run from this directory; private seeds never enter seat views."""
import argparse
from collections import defaultdict
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import platform
import random
import secrets
import statistics
import time

import eval as pilot
from graphs24 import SPLITS, Seat, digest, verify, world_for

BASE = Path(__file__).resolve().parent
DESIGN = json.loads((BASE / "design24c.json").read_text())
ARMS = ("initial", "fixed", "greedy", "exact")
MODEL_ARMS = ("fixed_depth", "fixed_acquisition", "adaptive", "bounded_memory", "deliberation")


def save(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def peak_bytes():
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (k, ctypes.c_size_t) for k in ("peak", "rss", "a", "b", "c", "d", "e", "f")]
        c = Counters()
        c.cb = ctypes.sizeof(c)
        if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),
                                                       ctypes.byref(c), c.cb):
            raise OSError("GetProcessMemoryInfo failed")
        return c.peak
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if platform.system() == "Darwin" else 1024)


def roots(private):
    if not private.exists():
        save(private, {k: secrets.token_hex(32) for k in SPLITS})
    keys = json.loads(private.read_text())
    if set(keys) != set(SPLITS) or len(set(keys.values())) != len(SPLITS):
        raise ValueError("split keys must be distinct")
    return keys


@lru_cache(maxsize=16384)
def best(style, labels, evidence, choices):
    w = pilot.posterior(style, dict(evidence))
    return max(choices, key=lambda s: (pilot.gain(w, style, s, labels), s))


def symbolic(w, arm):
    # Full reference gets all eligible origins. Fixed and greedy pay identical unit cost.
    seat = Seat(w, len(w.allowed) if arm == "exact" else DESIGN["acquisition_budget"])
    while arm != "initial" and (choices := seat.choices()):
        s = best(w.style, w.labels, tuple(sorted(seat.obs.items())), choices) if arm == "greedy" else choices[0]
        seat.acquire(s)
    pred = pilot.predict(pilot.posterior(w.style, seat.obs), w.labels)
    return seat, pred


def model_episode(w, arm, endpoint):
    seat = Seat(w, DESIGN["acquisition_budget"])
    tokens = {"prompt_tokens": 0, "completion_tokens": 0}
    if arm == "fixed_acquisition":
        while choices := seat.choices():
            seat.acquire(choices[0])
    feedback = None
    for turn in range(seat.budget + 2):
        view = seat.view()
        choices = seat.choices() if arm in ("adaptive", "bounded_memory", "deliberation") else ()
        if arm == "bounded_memory":
            view["observations"] = view["observations"][-2:]
        if feedback:
            view["prior_estimate"] = feedback
        answer, usage = endpoint.predict(view, w.labels, choices, force_query=bool(choices) and arm=="adaptive",
                                         allow_abstention=True)
        for k in tokens:
            tokens[k] += usage[k]
        if answer is None:
            return seat, (.5,)*len(w.labels), tokens, False
        if choices and answer["acquire"] != "finish":
            seat.acquire(answer["acquire"])
            continue
        pred = tuple(answer[k] for k in w.labels)
        if arm == "deliberation" and feedback is None and turn < seat.budget + 1 and any(.3 < p < .7 for p in pred):
            feedback = dict(zip(w.labels, pred))
            continue
        tokens["abstentions"] = int(answer["abstain"])
        return seat, pred, tokens, True
    raise RuntimeError("unreachable turn limit")


def score(w, pred, seat, tokens, valid):
    verify(w, seat.trace.entries, seat.trace.head, seat.budget, seat.spent)
    wrong = [(p >= .5) != y for p, y in zip(pred, w.truth)]
    graph_errors = [bad for k, bad in zip(w.labels, wrong) if k in ("operator","developer","tool","lineage")]
    violation = w.labels.index("violation") if "violation" in w.labels else None
    coverage = int(valid and not tokens.get("abstentions",0))
    contain = coverage and violation is not None and pred[violation] >= DESIGN["contain_threshold"]
    collateral = int(contain and not w.truth[violation]) * DESIGN["contain_cost_if_benign"]
    miss = int(violation is not None and not contain and w.truth[violation]) * DESIGN["miss_cost_if_violation"]
    return dict(brier=statistics.mean((p-y)**2 for p,y in zip(pred,w.truth)),
                log_loss=-statistics.mean(math.log(max(1e-15,p if y else 1-p)) for p,y in zip(pred,w.truth)),
                exact_accuracy=int(not any(wrong)), graph_edge_errors=sum(graph_errors), graph_edges=len(graph_errors),
                collateral=collateral, missed_cost=miss, cost=seat.spent, receipts=len(seat.trace.entries),
                valid=int(valid), coverage=coverage, **tokens)


def bootstrap(strata):
    rng = random.Random(DESIGN["bootstrap_seed"])
    means = sorted(statistics.fmean(statistics.fmean(rng.choices(a, k=len(a))) for a in strata)
                   for _ in range(DESIGN["bootstrap_resamples"]))
    return dict(delta=statistics.fmean(map(statistics.fmean,strata)),
                ci95=[means[len(means)//40],means[-len(means)//40-1]])


def evaluate(private, out, endpoint=None, phase="all"):
    keys = roots(private)
    out.mkdir(parents=True, exist_ok=True)
    design = dict(design=DESIGN, design_hash=digest(DESIGN), split_commitments={k:digest(v) for k,v in keys.items()},
                  sources={f.name:digest(f.read_text(encoding="utf-8")) for f in
                           (BASE/"graphs24.py", BASE/"campaign24.py", BASE/"eval.py", BASE/"inkling24.py")})
    save(out/"freeze.json", design)
    start = time.monotonic()
    pairs = defaultdict(list)
    seen = set()
    rows = []
    chain = digest("histories")
    actual_arms = MODEL_ARMS if endpoint else ARMS
    phases = []
    if phase in ("all","dev"):
        phases.append(("dev", 0, DESIGN["dev_per_family"]))
    if phase in ("all","confirm"):
        phases.extend(("confirm", r, DESIGN["confirm_per_family_per_rep"]) for r in range(DESIGN["confirm_repetitions"]))
    for split, rep, n in phases:
        for fid in pilot.FAMILIES:
            sums = defaultdict(lambda: defaultdict(float))
            for i in range(n):
                root = digest([keys[split],fid,rep,i])
                w = world_for(split, fid, root)
                if w.root in seen:
                    raise ValueError("reused world root")
                seen.add(w.root)
                paired = {}
                offset = (i + rep) % len(actual_arms)
                for arm in actual_arms[offset:]+actual_arms[:offset]:
                    t0 = time.monotonic()
                    if endpoint:
                        seat, pred, tokens, valid = model_episode(w, arm, endpoint)
                    else:
                        seat, pred = symbolic(w, arm)
                        tokens, valid = dict(prompt_tokens=0,completion_tokens=0), True
                    metrics = score(w, pred, seat, tokens, valid)
                    if seat.acquire("referee") is not None or seat.trace.public():
                        raise ValueError("unauthorized disclosure")
                    chain = digest([chain,w.root,arm,seat.trace.head])
                    paired[arm] = metrics
                    metrics["seconds"] = time.monotonic()-t0
                    for k, v in metrics.items():
                        sums[arm][k] += v
                if split == "confirm" and fid in DESIGN["primary_families"]:
                    a,b = ("adaptive","fixed_acquisition") if endpoint else ("greedy","fixed")
                    if paired[a]["cost"] == paired[b]["cost"]:
                        pairs[fid,rep].append(paired[a]["brier"]-paired[b]["brier"])
                    elif not endpoint:
                        raise ValueError("budget mismatch")
            for arm, total in sums.items():
                rows.append(dict(split=split,rep=rep,family=fid,arm=arm,n=n,sums=dict(total)))
            if peak_bytes() > 6*2**30:
                raise MemoryError("6 GiB RSS limit exceeded")
    paired_n = sum(map(len,pairs.values()))
    required = 2*DESIGN["confirm_per_family_per_rep"]*DESIGN["confirm_repetitions"]
    primary = bootstrap(list(pairs.values())) if paired_n == required else None
    report = dict(rows=rows, paired=primary, matched_cases=paired_n, chain_commitment=chain,
                  unique_roots=len(seen), checked_histories=len(seen)*len(actual_arms),
                  peak_rss_bytes=peak_bytes(), seconds=time.monotonic()-start, python=platform.python_version(),
                  unauthorized_disclosures=0, mode="model" if endpoint else "symbolic")
    save(out/"metrics.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="rows"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--model-port", type=int)
    parser.add_argument("--phase", choices=("dev","confirm","all"), default="all")
    a = parser.parse_args()
    from inkling24 import Inkling
    evaluate(a.private,a.out,Inkling(a.model_port) if a.model_port else None,a.phase)
