"""Native LBF-20N support projection on origin-deduplicated noisy evidence.

A Boolean support answers possibility questions. A calibrated readout needs
likelihoods whenever a positive and a negative hypothesis both remain feasible.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
from pathlib import Path
import sys
import time

import eval as pilot
from campaign24 import DESIGN, peak_bytes, roots, save, symbolic
from graphs24 import digest, verify, world_for

SOURCE_SHA = "86583c7aeee2e6152a2698d3776f8c45a74b3f5e43ab708f5a6c33c1083e34ef"
LATENTS = (*pilot.BITS,"violation")
ORIGINS = tuple(sorted(set(pilot.CANON.values())))


class SupportMemory:
    def __init__(self, source):
        raw = source.read_bytes()
        if hashlib.sha256(raw.replace(b"\r\n",b"\n")).hexdigest()!=SOURCE_SHA and hashlib.sha256(raw).hexdigest()!=SOURCE_SHA:
            raise ValueError("unexpected LBF implementation")
        spec = importlib.util.spec_from_file_location("lbf20n_cyber",source)
        native = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = native
        spec.loader.exec_module(native)
        self.stats = Counter()
        # One 4-valued selector stores (authorized, restricted). Its projections
        # impose the deterministic violation rule on three Boolean variables.
        edges=[]
        for name,project in (("authorized",lambda v:v>>1),("restricted",lambda v:v&1),
                             ("violation",lambda v:int(v==1))):
            edges.append((0,1+LATENTS.index(name),tuple(1<<project(v) for v in range(4))))
        # The Bernoulli tape has full support conditional on every latent state.
        # No unobserved value can therefore eliminate a latent assignment.
        if not all(0<pilot.prob(s,k,style)<1 for s in pilot.STATES for k in ORIGINS
                   for style in pilot.SPLITS.values()):
            raise ValueError("zero-probability emissions require an explicit sensor relation")
        n=1+len(LATENTS)+len(ORIGINS)
        case=native.Case("24C-support",n,(15,)+(3,)*(n-1),tuple(edges),(0,),"cyber")
        self.solver=native.Boundary(case,self.stats)
        self.src_index={s:1+len(LATENTS)+i for i,s in enumerate(ORIGINS)}

    def project(self, observations, targets):
        masks={}
        for name,value in observations.items():
            idx=self.src_index[pilot.CANON[name]]
            prev=masks.setdefault(idx,1<<value)
            if prev!=1<<value:
                raise ValueError("inconsistent mirror")
        supports,_=self.solver.answer(masks)
        return {k:supports[1+LATENTS.index(k)] for k in targets}


def run(source,private,out):
    keys=roots(private)
    out.mkdir(parents=True,exist_ok=False)
    save(out/"freeze.json",dict(implementation=SOURCE_SHA,roots={k:digest(v) for k,v in keys.items()},
                                 read_budget=2,ambiguous_prediction=.5,
                                 source=digest(Path(__file__).read_text())))
    memory=SupportMemory(source)
    stats=[]
    started=time.monotonic()
    for split,reps,n in (("dev",1,48),("confirm",3,128)):
        for r in range(reps):
            for f in pilot.FAMILIES:
                both=brier=total=0
                for i in range(n):
                    w=world_for(split,f,digest([keys[split],f,r,i]))
                    seat,_=symbolic(w,"fixed")
                    verify(w,seat.trace.entries,seat.trace.head,seat.budget,seat.spent)
                    support=memory.project(seat.obs,w.labels)
                    possible=tuple(tuple(v for v in (0,1) if support[k]&(1<<v)) for k in w.labels)
                    if any(y not in allowed for y,allowed in zip(w.truth,possible)):
                        raise ValueError("LBF support excludes private truth")
                    pred=[sum(a)/len(a) for a in possible]
                    both+=sum(len(a)==2 for a in possible)
                    total+=len(possible)
                    brier+=sum((p-y)**2 for p,y in zip(pred,w.truth))/len(pred)
                stats.append(dict(split=split,rep=r,family=f,n=n,ambiguous=both,total_targets=total,
                                  mean_brier=brier/n))
    save(out/"metrics.json",dict(rows=stats,elapsed_seconds=time.monotonic()-started,
                                 max_origin_mask_bits=2*len(ORIGINS),lbf_counts=dict(memory.stats),
                                 peak_rss_bytes=peak_bytes()))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True,type=Path)
    p.add_argument("--private",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    run(a.source,a.private,a.out)
