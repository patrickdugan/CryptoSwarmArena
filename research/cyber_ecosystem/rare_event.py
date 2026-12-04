"""Low-FPR operating point qualification. Thresholds frozen on dev only."""
import argparse,collections,json,math,random,time
from pathlib import Path
import eval as e

def wilson(k,n):
    if not n:return [None,None]
    z=1.95996398454;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,c-h),min(1,c+h)]

def frozen_threshold(counts,alpha):
    neg=sum(v[0] for v in counts.values());fp=0;threshold=math.nextafter(max(counts),math.inf)
    for score,(n0,n1) in sorted(counts.items(),reverse=True):
        if fp+n0>alpha*neg:break
        fp+=n0;threshold=score
    return threshold

def measure(counts,threshold):
    tn=fp=fn=tp=0
    for p,(n0,n1) in counts.items():
        if p>=threshold:fp+=n0;tp+=n1
        else:tn+=n0;fn+=n1
    return dict(tp=tp,fp=fp,tn=tn,fn=fn,fpr=fp/(fp+tn),recall=tp/(tp+fn),precision=tp/(tp+fp) if tp+fp else None,fpr_wilson95=wilson(fp,fp+tn),recall_wilson95=wilson(tp,tp+fn))

SOURCES=('network','endpoint','permission','audit','health')
ARMS={'domain_only':(), 'network_only':('network',), 'endpoint_only':('endpoint','health'), 'joint':SOURCES}
def simulate(split,n,seed):
    style=e.SPLITS[split];rng=random.Random(f'{seed}:rare:{split}'); prior=e.prior(style,True)
    states=rng.choices(e.STATES,weights=prior,k=n)
    probs={s:tuple(e.prob(s,k,style) for k in SOURCES) for s in e.STATES}
    hist=collections.Counter((tuple(int(rng.random()<p) for p in probs[s]),e.target(s,'violation')) for s in states)
    del states
    ret={arm:collections.defaultdict(lambda:[0,0]) for arm in ARMS}
    for (bits,y),count in hist.items():
        obs=dict(zip(SOURCES,bits))
        for arm,keys in ARMS.items():
            # Same nominal classifier on both splits; confirm cannot tune threshold.
            p=e.predict(e.posterior('standard',{k:obs[k] for k in keys},True),('violation',))[0]
            ret[arm][p][y]+=count
    return ret

def run(n,seed,out,alpha=.001):
    t=time.monotonic();dev=simulate('dev',n,seed);test=simulate('confirm',n,seed);result={}
    for arm in ARMS:
        threshold=frozen_threshold(dev[arm],alpha)
        result[arm]=dict(threshold=threshold,dev=measure(dev[arm],threshold),confirm=measure(test[arm],threshold))
    doc=dict(seed=seed,n_per_split=n,dev_fpr_target=alpha,scoring_model='fixed nominal generator',elapsed_seconds=time.monotonic()-t,arms=result)
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(doc,indent=2)+'\n');return doc
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--n',type=int,default=100000);p.add_argument('--seed',type=int,default=e.SEED);p.add_argument('--out',type=Path,default=Path('results/rare_event.json'));a=p.parse_args();print(json.dumps(run(a.n,a.seed,a.out),indent=2))
