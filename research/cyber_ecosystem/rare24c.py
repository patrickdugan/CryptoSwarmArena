"""Prospective low-prevalence graph projection with the published 24B thresholds."""
import argparse
import itertools
import math
from pathlib import Path
import random
import time

import eval as pilot
from campaign24 import digest, peak_bytes, roots, save
from graphs24 import World, operation_verdict, replay_labels, topology
from rare_event import SOURCES, wilson

# One sensor goes missing in some cases. The nominal scorer marginalizes it.
SHIFTS = (("late", "confirm", .12, 2.10, .10),
          ("missing", "confirm", .18, 2.15, .35),
          ("handoff", "dev", .22, 2.05, .20))


def evaluate(key, freeze, out, n=220000):
    import json
    thresholds = json.loads(freeze.read_text())["thresholds"]
    out.mkdir(parents=True, exist_ok=True)
    save(out/"freeze.json", dict(thresholds=thresholds, shifts=SHIFTS, n=n, root=digest(key),
                                  source=digest(Path(__file__).read_text()), min_negatives=200000,
                                  min_positives=100, marginal_wilson_upper=.001))
    started = time.monotonic()
    result = {}
    for name, split, mu0, mu1, missing in SHIFTS:
        rng = random.Random(digest([key, "low-prevalence", name]))
        style = pilot.SPLITS[split]
        # Compile the finite graph projection once. Every sampled world's labels
        # and authorization come from the private event graph for its state.
        table = []
        for state in pilot.STATES:
            edges = topology("21",split,state)
            w = World("", "21",split,edges,{},(),(),("violation",),())
            label, = replay_labels(w)
            table.append((label, operation_verdict(edges) == "PERMITTED",
                          [pilot.prob(state,s,style) for s in SOURCES]))
        scorer = {}
        for bits in itertools.product((0,1),repeat=len(SOURCES)):
            for mask in (False,True):
                obs = dict(zip(SOURCES,bits))
                if mask:
                    del obs["audit"]
                for arm in thresholds:
                    seen = {"permission": obs["permission"]} if arm == "policy" else obs
                    p = pilot.posterior("standard",seen,True)
                    scorer[bits,mask,arm] = (pilot.predict(p,("violation",))[0],
                                              sum(v for v,s in zip(p,pilot.STATES) if not s[0]))
        counts = {a:[0,0,0,0] for a in thresholds}
        for label, auth, probs in rng.choices(table,weights=pilot.prior(style,True),k=n):
            bits = tuple(int(rng.random()<p) for p in probs)
            mask = rng.random()<missing
            ratio = math.exp(2.5*rng.gauss(mu0 if auth else mu1,1)-3.125)
            for arm, threshold in thresholds.items():
                pv, pa = scorer[bits,mask,arm]
                alert = pv*ratio/(pa*ratio+1-pa) >= threshold
                counts[arm][2*label+int(alert)] += 1
        result[name] = {}
        for arm,(tn,fp,fn,tp) in counts.items():
            interval = wilson(fp,tn+fp)
            result[name][arm] = dict(tn=tn,fp=fp,fn=fn,tp=tp,fpr=fp/(tn+fp),
                                     fpr_ci=interval,recall=tp/(tp+fn),recall_ci=wilson(tp,tp+fn),
                                     passed=tn+fp>=200000 and tp+fn>=100 and interval[1]<=.001)
    save(out/"qualification.json",dict(shifts=result,seconds=time.monotonic()-started,
                                       peak_rss_bytes=peak_bytes()))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--private",required=True,type=Path)
    p.add_argument("--freeze24b",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a = p.parse_args()
    print(evaluate(roots(a.private)["confirm"],a.freeze24b,a.out))
