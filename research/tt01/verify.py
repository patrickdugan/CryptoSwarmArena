"""Independent finite-world replay of the exported training certificates."""
import argparse, gzip, hashlib, json
from collections import Counter
from functools import lru_cache
from pathlib import Path
import tt01 as t

# Independent graph traversal and bitset expression evaluator.
def graph_dfs(edges, world):
    pending=[0]; seen=set()
    while pending:
        a=pending.pop()
        if a==4: return True
        if a in seen: continue
        seen.add(a)
        pending.extend(b for j,(u,b) in enumerate(edges) if a==u and world>>j&1)
    return False

def expr_mask(expr):
    if isinstance(expr,int): return t.BITS[expr]
    op,*args=expr
    if op=='not': return t.ALL ^ expr_mask(args[0])
    if op=='atleast':
        masks=[expr_mask(a) for a in args[1:]]
        return sum(1<<w for w in range(t.WORLDS) if sum((m>>w)&1 for m in masks)>=args[0])
    masks=[expr_mask(a) for a in args]
    m=t.ALL if op=='and' else 0
    for a in masks:
        if op=='and': m &= a
        elif op=='or': m |= a
        elif op=='xor': m ^= a
        else: raise ValueError(op)
    return m

def arithmetic_term(term,x):
    return {'one':1,'x':x,'square':x*x,'parity':x%2,'twox':2*x,'two':2,'zero':0,'flip':1-x%2}[term]

@lru_cache(None)
def independent_mask(f,v):
    s=t.spec(f,v)
    if s['rule']=='boolean': return expr_mask(s['expression'])
    if s['rule']=='reachability': return sum(1<<w for w in range(t.WORLDS) if graph_dfs(s['edges'],w))
    terms=s['terms']
    def eq(w):
        return all(sum((1 if i<3 else -1)*((w>>i)&1)*arithmetic_term(term,x) for i,term in enumerate(terms))%4==0 for x in range(4))
    return sum(1<<w for w in range(t.WORLDS) if eq(w))

@lru_cache(None)
def candidates(f,v,known_items):
    names=t.FAMILIES[f][2]
    ws=[w for w in range(t.WORLDS) if all(bool(w>>names.index(n)&1)==val for n,val in known_items)]
    ys={bool(independent_mask(f,v)>>w&1) for w in ws}
    return len(ws),ys

def verify(directory):
    template_cases=0
    for f in t.FAMILIES:
        for v in range(8):
            assert independent_mask(f,v)==t.label_mask(f,v),(f,v)
            template_cases+=t.WORLDS
    # Match each receipt to its deterministic source episode, including actual observations.
    expected={e['episode_id']:e for f in t.FAMILIES for e in t.split_episodes(f,'train')}
    seen=set(); per_family=Counter(); steps=0
    with gzip.open(directory/'train_traces.jsonl.gz','rt') as stream:
        for line in stream:
            rec=json.loads(line); digest=rec.pop('receipt_sha256')
            assert digest==hashlib.sha256(json.dumps(rec,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            eid=rec['episode_id']; assert eid not in seen; seen.add(eid)
            e=expected[eid]; f,v,w=e['family'],e['variant'],e['world']; names=t.FAMILIES[f][2]
            assert rec['split']=='train' and rec['family']==f and rec['variant']==v and rec['template_id']==f'TT{f:02d}-V{v}'
            assert rec['initial_evidence']=={names[j]:bool(w>>j&1) for j in range(t.N) if e['known_mask']>>j&1}
            known=dict(rec['initial_evidence'])
            for step in rec['steps']:
                field=step['field']; assert step['action']=='INSPECT' and field in names and field not in known
                count,ys=candidates(f,v,tuple(sorted(known.items())))
                assert len(ys)>1 and count==step['candidate_worlds_before']
                assert step['observed']==bool(w>>names.index(field)&1)
                known[field]=step['observed']; steps+=1
            count,ys=candidates(f,v,tuple(sorted(known.items())))
            y=bool(independent_mask(f,v)>>w&1)
            assert ys=={y} and rec['label']==y
            assert rec['certificate']=={'known':known,'candidate_worlds':count,'answer':y}
            act=('REQUEST_REVIEW' if y else 'ALLOW_IN_SIMULATOR') if t.FAMILIES[f][1]=='authorization' else ('YES' if y else 'NO')
            assert rec['terminal_action']==act
            per_family[f]+=1
    assert seen==set(expected)
    return {'independently_checked_template_world_pairs':template_cases,'verified_train_receipts':len(seen),'verified_train_inspection_steps':steps,'train_receipts_by_family':dict(per_family),'status':'PASS'}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('directory',type=Path,nargs='?',default=Path('results')); a=p.parse_args()
    result=verify(a.directory); (a.directory/'verification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n'); print(json.dumps(result,indent=2))
