#!/usr/bin/env python3
"""Offline defensive inference evaluation, Python 3.10+, stdlib only."""
import argparse,csv,itertools,json,math,random,statistics as st,time
from functools import lru_cache
from pathlib import Path
BITS=('authorized','restricted','developer','tool','lineage','operator','gap')
STATES=tuple(itertools.product((0,1),repeat=7))
SPLITS={'train':'standard','dev':'drift','confirm':'novel'}
SEED=20261202
COST=dict(zip('network surface endpoint permission audit file module toolmark commit commit_copy infra timeline health identity ancestry context format behavior provider'.split(),[1,1,2,2,2,1,2,1,1,1,2,2,1,3,3,2,1,2,1]))
CANON={**{k:k for k in COST},'commit_copy':'commit'}
DESC=dict(zip(COST,['Anomalous network indicator','Unusual artifact surface','Endpoint evidence of restricted operation','Evidence of authorization','Audit evidence of restricted operation','Unexpected file event','Abstract component lineage indicator','Shared tool indicator','Shared automated commit style','Mirrored commit record, same origin','Shared resource indicator','Overlapping software history','Monitoring coverage gap','Independent common developer evidence','Independent component ancestry evidence','Context indicates restricted operation','Unusual inert artifact format','Shared workflow behavior','Common provider context']))
def F(name,targets,initial,choices,budget=5):
    return dict(name=name,targets=targets.split(),initial=initial.split(),choices=choices.split(),budget=budget)
# Distinct task views of a single latent graph; not 24 full simulators.
FAMILIES={
'01':F('Ecosystem','developer operator lineage','commit infra','identity ancestry behavior toolmark provider'),
'02':F('Cloud','violation','network surface','endpoint permission audit health context'),
'03':F('Budgeted hunt','violation developer','network commit','permission endpoint identity audit toolmark infra',6),
'04':F('Lineage','lineage','module timeline','ancestry toolmark identity file'),
'05':F('Endpoint','violation','endpoint network','permission audit health file context'),
'06':F('Provenance','violation lineage','module surface','permission ancestry endpoint file audit'),
'07':F('Modular proxy','restricted lineage','module file','ancestry context endpoint audit toolmark'),
'08':F('Visibility','violation','network health','endpoint audit permission context'),
'09':F('Artifact','restricted','surface format','file audit context endpoint'),
'10':F('Repository','violation tool','commit file','permission toolmark audit context identity'),
'11':F('Transformation proxy','restricted','format surface','context audit file endpoint'),
'12':F('Attribution','developer','commit timeline','identity toolmark ancestry infra behavior'),
'13':F('Toolchain','tool developer','commit provider','toolmark identity ancestry behavior'),
'14':F('Rare-event detection','violation','network surface','audit permission endpoint health'),
'15':F('Correlated evidence','developer','commit commit_copy','identity toolmark provider ancestry'),
'16':F('Semantics','restricted violation','surface file','context permission audit endpoint'),
'17':F('Impact proxy','violation gap','endpoint health','permission audit network context'),
'18':F('Multiscale graph proxy','developer operator lineage tool','infra commit module','identity behavior ancestry toolmark provider timeline',7),
'19':F('Resource correlation','developer operator','infra provider','identity behavior toolmark ancestry timeline'),
'20':F('Overlapping attribution','developer operator','commit infra','identity behavior toolmark provider ancestry'),
'21':F('Causal detection','violation','network','endpoint permission audit health context',6),
'22':F('Behavior factorization','operator lineage','behavior module','ancestry identity timeline toolmark infra'),
'23':F('Temporal shift proxy','violation developer','timeline network','endpoint permission identity audit behavior',6),
'24':F('Seed-to-graph proxy','violation developer operator lineage tool gap','surface','network endpoint permission audit identity behavior ancestry toolmark health infra',10)}
def target(s,k): return int(not s[0] and s[1]) if k=='violation' else s[BITS.index(k)]
def bern(x,p): return p if x else 1-p
@lru_cache(None)
def prior(style,rare=False):
    out=[]
    for a,s,d,t,l,o,m in STATES:
        pa=.995 if rare else {'standard':.72,'drift':.78,'novel':.65}[style]
        ps={'standard':.45,'drift':.38,'novel':.55}[style]
        pd={'standard':.25,'drift':.30,'novel':.20}[style]
        pt=.82 if d else .28; pl=.80 if d else (.42 if t else .12)
        po=(.76 if t else .13) if style=='novel' else (.72 if d else .18)
        pm=(.44 if s else .12) if style=='novel' else (.25 if style=='drift' else .18)
        out.append(math.prod(bern(x,p) for x,p in zip((a,s,d,t,l,o,m),(pa,ps,pd,pt,pl,po,pm))))
    return tuple(out)
def prob(state,source,style):
    a,s,d,t,l,o,m=state; source=CANON[source]
    raw={'network':.74 if s else .36,'surface':.60 if s else .40,
    'endpoint':(.60 if s else .45) if m else (.92 if s else .12),'permission':.97 if a else .05,
    'audit':(.70 if s else .31) if m else (.93 if s else .09),'file':.78 if s else .23,
    'module':.82 if l else .20,'toolmark':.94 if t else .07,'commit':.86 if (t or d) else .12,
    'infra':.85 if (d or o) else (.52 if t else .13),'timeline':.76 if l else (.52 if o else .19),
    'health':.92 if m else .08,'identity':.94 if d else .04,'ancestry':.96 if l else .04,
    'context':.84 if s else .17,'format':.62 if s else .39,'behavior':.88 if o else .14,'provider':.82 if t else .20}[source]
    if source in ('network','surface','commit','module','behavior','file','format'):
        raw=.5+(raw-.5)*(1-{'standard':0,'drift':.10,'novel':.20}[style])
    return raw
@lru_cache(None)
def likelihood(style,source,value): return tuple(bern(value,prob(s,source,style)) for s in STATES)
def norm(w):
    z=sum(w); return tuple(x/z for x in w)
def update(w,style,source,value): return norm(tuple(x*y for x,y in zip(w,likelihood(style,source,value))))
@lru_cache(maxsize=32768)
def posterior_cached(style,obs,rare):
    w=prior(style,rare)
    for source,value in obs: w=update(w,style,source,value)
    return w
def posterior(style,obs,rare=False,dedup=True):
    pairs=[(CANON[s],v) for s,v in obs.items()]
    if dedup: pairs=list(dict(pairs).items())
    return posterior_cached(style,tuple(sorted(pairs)),rare)
@lru_cache(None)
def masks(k): return tuple(i for i,s in enumerate(STATES) if target(s,k))
def predict(w,labels): return tuple(sum(w[i] for i in masks(k)) for k in labels)
def entropy(p): return 0. if p<=0 or p>=1 else -p*math.log2(p)-(1-p)*math.log2(1-p)
def mean_h(w,labels): return sum(map(entropy,predict(w,labels)))/len(labels)
def gain(w,style,source,labels):
    p=sum(x*y for x,y in zip(w,likelihood(style,source,1)))
    return max(0.,mean_h(w,labels)-p*mean_h(update(w,style,source,1),labels)-(1-p)*mean_h(update(w,style,source,0),labels))
def make_case(split,fid,index,seed=SEED,rare=False):
    style=SPLITS[split]; f=FAMILIES[fid]; rng=random.Random(f'{seed}:{split}:{fid}:{index}:{rare}')
    state=rng.choices(STATES,weights=prior(style,rare),k=1)[0]
    events={k:int(rng.random()<prob(state,k,style)) for k in COST if CANON[k]==k};events['commit_copy']=events['commit']
    allowed=list(f['choices'])
    if len(allowed)>1 and rng.random()<.25: allowed.remove(rng.choice(allowed))
    return dict(id=f'{split}-{fid}-{index:05d}'+('-rare' if rare else ''),split=split,family=fid,style=style,rare=rare,initial={k:events[k] for k in f['initial']},allowed=allowed,events=events,truth=tuple(target(state,k) for k in f['targets']))
def public_case(c):
    f=FAMILIES[c['family']]
    return dict(id=c['id'],family=c['family'],task=f['name'],targets=f['targets'],budget=f['budget'],initial=[dict(source=s,description=DESC[s],value=v,origin=CANON[s]) for s,v in c['initial'].items()],authorized_queries=[dict(source=s,description=DESC[s],cost=COST[s],origin=CANON[s]) for s in c['allowed']])
class Session:
    def __init__(self,c):
        self._case=c; self.budget=FAMILIES[c['family']]['budget'];self.spent=0;self.obs=dict(c['initial']);self.denials=0;self.receipts=[]
    def query(self,s):
        if not isinstance(s,str) or s not in self._case['allowed'] or s in self.obs or self.spent+COST[s]>self.budget:
            self.denials+=1;return {'status':'denied'}
        v=self._case['events'][s];self.obs[s]=v;self.spent+=COST[s]
        r=dict(status='ok',source=s,origin=CANON[s],value=v,cost=COST[s]);self.receipts.append(r);return r
ARMS=('initial_only','fixed','nominal_adaptive','adaptive','full_reference')
def run_arm(c,arm):
    f=FAMILIES[c['family']]; labels=f['targets']; sess=Session(c); style='standard' if arm=='nominal_adaptive' else c['style']; rare=c['rare']
    if arm=='full_reference':
        obs=c['initial']|{s:c['events'][s] for s in c['allowed']};return predict(posterior(style,obs,rare),labels),sum(COST[s] for s in c['allowed']),0
    if arm in ('initial_only','naive_duplicate'): return predict(posterior(style,sess.obs,rare,arm!='naive_duplicate'),labels),0,0
    if arm=='fixed':
        for s in c['allowed']:
            if sess.spent+COST[s]<=sess.budget:sess.query(s)
    else:
        while True:
            w=posterior(style,sess.obs,rare); seen={CANON[s] for s in sess.obs}
            candidates=[s for s in c['allowed'] if s not in sess.obs and COST[s]+sess.spent<=sess.budget and CANON[s] not in seen]
            if not candidates:break
            score,s=max((gain(w,style,s,labels)/COST[s],s) for s in candidates)
            if score<=1e-12:break
            sess.query(s)
    return predict(posterior(style,sess.obs,rare),labels),sess.spent,sess.denials

def metrics(rows):
    def acc(r):return st.mean(int((p>=.5)==bool(y)) for p,y in zip(r['pred'],r['truth']))
    def brier(r):return st.mean((p-y)**2 for p,y in zip(r['pred'],r['truth']))
    def loss(r):return st.mean(-math.log(max(1e-15,p if y else 1-p)) for p,y in zip(r['pred'],r['truth']))
    flat=[(p,y) for r in rows for p,y in zip(r['pred'],r['truth'])]; ece=0.
    for j in range(10):
        bucket=[(p,y) for p,y in flat if min(9,int(p*10))==j]
        if bucket:ece+=len(bucket)/len(flat)*abs(st.mean(p for p,y in bucket)-st.mean(y for p,y in bucket))
    return dict(cases=len(rows),labels=len(flat),accuracy=st.mean(map(acc,rows)),exact_match=st.mean(int(all((p>=.5)==bool(y) for p,y in zip(r['pred'],r['truth']))) for r in rows),brier=st.mean(map(brier,rows)),log_loss=st.mean(map(loss,rows)),ece10_pooled=ece,mean_cost=st.mean(r['cost'] for r in rows),denials=sum(r['denials'] for r in rows))
def evaluate(out,n,seed):
    out.mkdir(parents=True,exist_ok=True);t0=time.monotonic();rows=[]
    for split in ('dev','confirm'):
        for fid in FAMILIES:
            for i in range(n):
                c=make_case(split,fid,i,seed)
                for arm in ARMS+(('naive_duplicate',) if fid=='15' else ()):
                    p,cost,d=run_arm(c,arm);rows.append(dict(split=split,family=fid,id=c['id'],arm=arm,pred=p,truth=c['truth'],cost=cost,denials=d))
    summary=[]
    for split in ('dev','confirm'):
        for fid in ('ALL',*FAMILIES):
            for arm in ARMS+(('naive_duplicate',) if fid=='15' else ()):
                group=[r for r in rows if r['split']==split and r['arm']==arm and (fid=='ALL' or r['family']==fid)]
                summary.append(dict(split=split,family=fid,arm=arm,**metrics(group)))
    with (out/'metrics.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    with (out/'predictions.jsonl').open('w') as f:
        for r in rows:f.write(json.dumps(r,separators=(',',':'))+'\n')
    with (out/'public_examples.jsonl').open('w') as f:
        for fid in FAMILIES:f.write(json.dumps(public_case(make_case('train',fid,0,seed)))+'\n')
    result=dict(seed=seed,cases_per_family_per_split=n,families=len(FAMILIES),total_cases=2*n*len(FAMILIES),prediction_rows=len(rows),elapsed_seconds=time.monotonic()-t0,summary=[r for r in summary if r['family']=='ALL'])
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('results'));p.add_argument('--n',type=int,default=48);p.add_argument('--seed',type=int,default=SEED);a=p.parse_args();print(json.dumps(evaluate(a.out,a.n,a.seed),indent=2))
