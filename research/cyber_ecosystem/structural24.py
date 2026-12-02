"""Two finite graph stress tests with topology-dependent targets and exact small-world inference."""
import argparse
from collections import defaultdict
from functools import lru_cache
import itertools
import math
from pathlib import Path
import random
import statistics

from campaign24 import DESIGN, bootstrap, roots, save
from graphs24 import digest

# CAUSAL edges are time-stamped forwarding permissions. HUNT edges are possible
# parent-to-child build relations. The tasks ask terminal authorization vs
# common-root and direct-parent reconstruction respectively.
TEMPLATES = {
    "21": {
        "train": ((0,1),(1,3),(3,5)),
        "dev": ((0,1),(0,2),(1,4),(2,4),(4,5)),
        "confirm": ((0,1),(1,2),(0,3),(2,5),(3,4),(4,5)),
    },
    "24": {
        "train": ((0,2),(1,3),(2,4),(2,5),(3,5)),
        "dev": ((0,2),(1,2),(0,3),(2,4),(3,5),(1,5)),
        "confirm": ((0,2),(1,3),(2,3),(2,4),(3,4),(3,5),(0,5)),
    },
}


def labels(fid, edges):
    reached={0:{0},1:{1}} if fid=="24" else {0:{0}}
    for _,a,b in sorted(edges):
        reached.setdefault(b,set()).update(reached.get(a,()))
    if fid=="21":
        return (int(0 not in reached.get(5,())),)
    return (int(bool(reached.get(4,set()) & reached.get(5,set()))),
            int(any(a==3 and b==5 for _,a,b in edges)))


def replay(fid, edges):
    def active(node, by, origin):
        return node==origin or any(active(a,t-1,origin) for t,a,b in edges if b==node and t<=by)
    if fid=="21":
        return (int(not active(5,100,0)),)
    return (int(any(active(4,100,i) and active(5,100,i) for i in (0,1))),
            int(any((a,b)==(3,5) for t,a,b in edges)))


@lru_cache(maxsize=12)
def possibilities(fid,split):
    shape=TEMPLATES[fid][split]
    worlds=[]
    for mask in itertools.product((0,1),repeat=len(shape)):
        # Common drift in a case correlates the observations even conditional
        # on the edge graph. Enumerate this nuisance bit in the exact reference.
        edges=[(i,*pair) for i,(pair,on) in enumerate(zip(shape,mask)) if on]
        y=labels(fid,edges)
        if y!=replay(fid,edges):
            raise ValueError("independent path enumerator disagrees")
        for noisy,p in ((False,.8),(True,.2)):
            worlds.append((mask,noisy,y,p*math.prod(.75 if bit else .25 for bit in mask)))
    return worlds


def reliability(split,noisy):
    return .57 if noisy else {"train":.96,"dev":.91,"confirm":.86}[split]


@lru_cache(maxsize=32768)
def posterior(fid,split,obs):
    weights=[]
    for mask,noisy,y,prior in possibilities(fid,split):
        p=reliability(split,noisy)
        weights.append((y,prior*math.prod(p if val==mask[i] else 1-p for i,val in obs)))
    z=sum(w for y,w in weights)
    pred=tuple(sum(y[i]*w for y,w in weights)/z for i in range(len(weights[0][0])))
    return pred,z


def impurity(ps):
    return statistics.fmean(p*(1-p) for p in ps)


@lru_cache(maxsize=32768)
def choose(fid,split,obs,choices):
    def expected_error(i):
        children=[posterior(fid,split,tuple(sorted((*obs,(i,v))))) for v in (0,1)]
        return sum(z*impurity(p) for p,z in children)/sum(z for p,z in children)
    return min(choices,key=expected_error)


def run(keys,out):
    out.mkdir(parents=True,exist_ok=False)
    save(out/"freeze.json",dict(source=digest(Path(__file__).read_text()),templates=TEMPLATES,
                                 roots={k:digest(v) for k,v in keys.items()},initial=1,reads=2,
                                 primary="paired mean Brier after two distinct origin reads",
                                 bootstrap=DESIGN["bootstrap_resamples"]))
    stats=[]
    strata=[]
    for split,reps,n in (("dev",1,48),("confirm",3,128)):
        for fid in ("21","24"):
            shape=TEMPLATES[fid][split]
            for rep in range(reps):
                diffs=[]
                sums=defaultdict(float)
                for idx in range(n):
                    rng=random.Random(digest([keys[split],"stress",fid,rep,idx]))
                    true=tuple(int(rng.random()<.75) for _ in shape)
                    edges=[(i,*pair) for i,(pair,on) in enumerate(zip(shape,true)) if on]
                    y=replay(fid,edges)
                    p=reliability(split,rng.random()<.2)
                    tape=tuple(bit if rng.random()<p else 1-bit for bit in true)
                    # The read catalogue omits one independently missing edge.
                    initial=rng.randrange(len(shape))
                    catalog=[i for i in range(len(shape)) if i!=initial]
                    if len(catalog)>2:
                        catalog.remove(rng.choice(catalog))
                    paired={}
                    for arm in ("fixed","greedy"):
                        obs=((initial,tape[initial]),)
                        remain=catalog.copy()
                        for turn in range(2):
                            i=remain[0] if arm=="fixed" else choose(fid,split,obs,tuple(remain))
                            remain.remove(i)
                            obs=tuple(sorted((*obs,(i,tape[i]))))
                        pred,_=posterior(fid,split,obs)
                        paired[arm]=statistics.fmean((a-b)**2 for a,b in zip(pred,y))
                        sums[arm]+=paired[arm]
                    diffs.append(paired["greedy"]-paired["fixed"])
                stats.append(dict(split=split,rep=rep,family=fid,n=n,mean_brier={a:s/n for a,s in sums.items()}))
                if split=="confirm":
                    strata.append(diffs)
    save(out/"metrics.json",dict(rows=stats,primary=bootstrap(strata),
                                 limitations="Secondary finite graph oracle study with two paid reads, separate from seat-trace qualification."))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--private",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    run(roots(a.private),a.out)
