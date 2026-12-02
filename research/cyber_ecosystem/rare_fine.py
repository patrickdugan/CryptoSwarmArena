"""Continuous synthetic authorization evidence; exploratory extension of coarse pilot."""
import argparse,collections,json,math,random,time
from pathlib import Path
import eval as e
from rare_event import frozen_threshold,measure,SOURCES
ARMS={'domain_only':(), 'network_only':('network',), 'endpoint_only':('endpoint','health'), 'policy_only':('permission',), 'joint':SOURCES}
CONT={'policy_only','joint'}
def simulate(split,n,seed):
    style=e.SPLITS[split];rng=random.Random(f'{seed}:rare-fine:{split}'); prior=e.prior(style,True)
    states=rng.choices(e.STATES,weights=prior,k=n)
    probs={s:tuple(e.prob(s,k,style) for k in SOURCES) for s in e.STATES}
    model={}
    for bits in __import__('itertools').product((0,1),repeat=len(SOURCES)):
        obs=dict(zip(SOURCES,bits))
        for arm,keys in ARMS.items():
            w=e.posterior('standard',{k:obs[k] for k in keys},True)
            pv=e.predict(w,('violation',))[0];pa0=sum(w[i] for i,s in enumerate(e.STATES) if not s[0]);model[bits,arm]=(pv,pa0)
    ret={arm:collections.defaultdict(lambda:[0,0]) for arm in ARMS}
    for s in states:
        bits=tuple(int(rng.random()<p) for p in probs[s]); y=e.target(s,'violation')
        mu=({'drift':.03,'novel':.12}[style] if s[0] else {'drift':2.4,'novel':2.1}[style])
        z=rng.gauss(mu,1.0)
        # Fixed nominal likelihood ratio N(2.5,1)/N(0,1); independent conditional on authorization.
        ratio=math.exp(2.5*z-3.125)
        for arm in ARMS:
            pv,pa0=model[bits,arm]
            p=pv*ratio/(pa0*ratio+1-pa0) if arm in CONT else pv
            ret[arm][p][y]+=1
    return ret

def run(n,seed,out):
    t=time.monotonic();dev=simulate('dev',n,seed);test=simulate('confirm',n,seed);result={}
    for arm in ARMS:
        threshold=frozen_threshold(dev[arm],.001)
        result[arm]=dict(threshold=threshold,dev=measure(dev[arm],threshold),confirm=measure(test[arm],threshold))
    doc=dict(seed=seed,n_per_split=n,dev_fpr_target=.001,design='exploratory follow-up to coarse score failure; independent regenerated roots; nominal scorer frozen across splits',elapsed_seconds=time.monotonic()-t,arms=result)
    out.write_text(json.dumps(doc,indent=2)+'\n');return doc
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--n',type=int,default=200000);p.add_argument('--seed',type=int,default=e.SEED);p.add_argument('--out',type=Path,default=Path('results/rare_event_fine.json'));a=p.parse_args();print(json.dumps(run(a.n,a.seed,a.out),indent=2))
