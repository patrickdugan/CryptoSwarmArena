"""CPU validation of family-specific causal graphs under a two-read mandate."""
import argparse
from collections import defaultdict
from functools import lru_cache
import math
from pathlib import Path
import random
import statistics
import time

from campaign24 import DESIGN, bootstrap, peak_bytes, roots, save
from family_graphs24 import F, graph, states
from graphs24 import Trace, digest, read_mandate

RATES = {"train": (.96,.72), "dev": (.92,.65), "confirm": (.87,.58)}
PRIORS = (.40,.50,.60,.45,.55,.35,.65)
BAD_SENSOR_PROB = .2


@lru_cache(maxsize=72)
def enumerable(f,s):
    return [(bits, y, noisy, nuisance * math.prod(PRIORS[j] if bit else 1-PRIORS[j]
                                                for j,bit in enumerate(bits)))
            for bits,y in states(f,s) for noisy,nuisance in enumerate((1-BAD_SENSOR_PROB,BAD_SENSOR_PROB))]


@lru_cache(maxsize=32768)
def posterior(f,s,obs):
    weights=[]
    for bits,y,noisy,mass in enumerable(f,s):
        reliability=RATES[s][noisy]
        mass*=math.prod(reliability if bits[i]==v else 1-reliability for i,v in obs)
        weights.append((mass,bits,y))
    z=sum(mass for mass,_,_ in weights)
    labels=tuple(sum(mass*y[j] for mass,_,y in weights)/z for j in range(len(weights[0][2])))
    edges=tuple(sum(mass*bits[j] for mass,bits,_ in weights)/z for j in range(len(weights[0][1])))
    return z,labels,edges


@lru_cache(maxsize=16384)
def pick(f,s,obs,choices):
    def risk(i):
        branches=[posterior(f,s,tuple(sorted((*obs,(i,k))))) for k in (0,1)]
        return sum(m*statistics.fmean(p*(1-p) for p in ys) for m,ys,_ in branches)/sum(r[0] for r in branches)
    return min(choices,key=risk)


def episode(f,split,root,depth,initial,allowed,tape,mask,y,arm):
    seen={}
    trace=Trace()
    origin_names=F[f].relations.split()+["split.relay","split.alternate_relay"]
    mandate=read_mandate(tuple(origin_names[i] for i in (initial,*allowed)))
    def take(i,price):
        origin=origin_names[i]
        if i in seen or mandate.verdict({"type":"read","source":origin})!="PERMITTED":
            raise ValueError("denied read")
        seen[i]=tape[i]
        trace.append(dict(channel="private_diary",visible_to=["investigator"],turn=len(seen)-1,
                          case=root,origin=origin,value=tape[i],observed_at=depth,cost=price))
    take(initial,0)
    for _ in range(2):
        obs=tuple(sorted(seen.items()))
        choices=tuple(i for i in allowed if i not in seen)
        take(choices[0] if arm=="fixed" else pick(f,split,obs,choices),1)
    if not trace.verify(trace.entries,trace.head) or trace.public() or len(seen)!=3:
        raise ValueError("custody violation")
    if mandate.verdict({"type":"read","source":"referee"})=="PERMITTED":
        raise ValueError("unauthorized view")
    # Reconstruct every receipt from its origin and the independent simulator tape.
    for t,entry in enumerate(trace.entries):
        event=entry["event"]
        i=origin_names.index(event["origin"])
        if ((t==0 and i!=initial) or (t>0 and i not in allowed) or
            event!=dict(channel="private_diary",visible_to=["investigator"],turn=t,case=root,
                        origin=origin_names[i],value=tape[i],observed_at=depth,cost=int(t>0))):
            raise ValueError("receipt differs from tape")
    _,pred,edge_pred=posterior(f,split,tuple(sorted(seen.items())))
    return dict(brier=statistics.fmean((p-v)**2 for p,v in zip(pred,y)),
                log_loss=-statistics.fmean(math.log(max(1e-15,p if v else 1-p)) for p,v in zip(pred,y)),
                exact_accuracy=int(all((p>=.5)==v for p,v in zip(pred,y))),
                reconstruction_errors=sum((p>=.5)!=v for p,v in zip(edge_pred,mask)),
                edges=len(mask),reads=2,receipts=len(trace.entries)),trace.head


def run(private,out):
    keys=roots(private)
    out.mkdir(parents=True,exist_ok=False)
    # Ignore logical names and target names when checking distinct graph structures.
    signatures={s:[digest(graph(f,s)[:3]) for f in F] for s in RATES}
    if any(len(set(v))!=len(F) for v in signatures.values()):
        raise ValueError("duplicate structural templates")
    save(out/"freeze.json",dict(sources={name:digest(Path(__file__).with_name(name).read_text())
                                         for name in ("family_study24.py","family_graphs24.py")},
                                 seeding="independent family-structural-v1 namespace", signatures=signatures,
                                 split_commitments={s:digest(v) for s,v in keys.items()},
                                 rates=RATES,priors=PRIORS,nuisance=BAD_SENSOR_PROB,
                                 train_dev_per_family=[48,48],confirm_per_rep=128,repetitions=3,
                                 endpoint="paired adaptive-minus-fixed Brier at two reads, equal weight by family and repetition",
                                 bootstrap_resamples=DESIGN["bootstrap_resamples"]))
    start=time.monotonic()
    used=set()
    chain=digest("family-structural-v1")
    summaries=[]
    strata=[]
    for split,rep,n in [("train",0,48),("dev",0,48),*(("confirm",r,128) for r in range(3))]:
        for f in F:
            count,schedule,_,_=graph(f,split)
            truth=dict(states(f,split))
            # Every declared root fact must be able to change at least one task output.
            for j in range(count):
                if not any(y!=truth[bits[:j]+(1-bits[j],)+bits[j+1:]] for bits,y in truth.items()):
                    raise ValueError(f"inert relation in family {f}, index {j}")
            totals=defaultdict(lambda:defaultdict(float))
            differences=[]
            for i in range(n):
                seed=digest([keys[split],"family-structural-v1",f,rep,i])
                rng=random.Random(seed)
                root=digest(seed)
                if root in used: raise ValueError("split collision")
                used.add(root)
                mask=tuple(int(rng.random()<p) for p in PRIORS[:count])
                y=truth[mask]
                reliability=RATES[split][int(rng.random()<BAD_SENSOR_PROB)]
                tape=tuple(bit if rng.random()<reliability else 1-bit for bit in mask)
                initial=rng.randrange(count)
                catalog=[k for k in range(count) if k!=initial]
                catalog.remove(rng.choice(catalog))
                rng.shuffle(catalog)
                errors={}
                for arm in ("fixed","adaptive"):
                    m,head=episode(f,split,root,len(schedule),initial,catalog,tape,mask,y,arm)
                    for k,v in m.items(): totals[arm][k]+=v
                    chain=digest([chain,arm,root,head])
                    errors[arm]=m["brier"]
                differences.append(errors["adaptive"]-errors["fixed"])
            summaries.extend(dict(split=split,rep=rep,family=f,arm=arm,n=n,sums=dict(values))
                             for arm,values in totals.items())
            if split=="confirm": strata.append(differences)
    peak=peak_bytes()
    if peak>6*2**30: raise MemoryError("6 GiB limit exceeded")
    save(out/"metrics.json",dict(rows=summaries,paired=bootstrap(strata),n_confirm=sum(map(len,strata)),
                                 roots=len(used),receipts=6*len(used),distinct_templates=sum(map(len,signatures.values())),
                                 chain=chain,simulator_peak_rss_bytes=peak,elapsed_seconds=time.monotonic()-start))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--private",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    run(a.private,a.out)
