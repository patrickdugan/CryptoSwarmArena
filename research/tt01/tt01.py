"""TT-01: inert, offline defensive reasoning microbenchmark (stdlib only)."""
from __future__ import annotations
import argparse, collections, csv, functools, gzip, hashlib, itertools, json, math, random, resource, time
from pathlib import Path

N = 6
WORLDS = 1 << N
ALL = (1 << WORLDS) - 1
BITS = tuple(sum(1 << x for x in range(WORLDS) if x & (1 << j)) for j in range(N))
SPLITS = {'train': (3072, range(4)), 'dev': (512, range(4, 6)), 'confirm': (512, range(6, 8))}
SEED = 20261202
# Every edge is an abstract Boolean relation, never a host or network operation.
GRAPHS = (
 ((0,1),(1,4),(0,2),(2,4),(1,2),(2,3)),
 ((0,1),(0,2),(1,3),(2,3),(3,4),(1,4)),
 ((0,1),(1,2),(2,4),(1,3),(3,4),(0,4)),
 ((0,1),(1,2),(2,3),(3,4),(0,2),(1,3)),
 ((0,1),(0,2),(1,3),(2,3),(3,4),(2,4)),
 ((0,1),(1,2),(2,1),(2,3),(3,4),(0,3)),
 ((0,1),(1,2),(1,3),(2,4),(3,4),(2,3)),
 ((0,1),(1,2),(2,4),(0,3),(3,2),(3,4)),
)
# Prefix expression AST: integer leaves denote fact indices. All formulas are public.
def A(*x): return ('and', *x)
def O(*x): return ('or', *x)
def X(*x): return ('xor', *x)
def M(x): return ('not', x)
def K(k,*x): return ('atleast', k, *x)
# Each family has distinct domain facts and a public, split-specific decision rule.
# Each rule describes synthetic evidence or policy, not real-world attack behavior.
FAMILIES = {
 1: ('preview_boundary', 'authorization', ('preview_relation','renderer_relation','bridge_relation','host_relation','scope_relation','alternate_relation')),
 2: ('dependency_integrity', 'authorization', ('component_link','integrity_link','resource_link','permission_link','provenance_link','alternate_link')),
 3: ('behavioral_observability', 'authorization', ('event_relation','audit_relation','runtime_relation','scope_relation','correlation_relation','alternate_relation')),
 4: ('latent_capability', 'authorization', ('module_relation','registry_relation','dependency_relation','scope_relation','optional_relation','alternate_relation')),
 5: ('capability_composition', 'authorization', ('grant_relation','delegation_relation','component_relation','resource_relation','scope_relation','alternate_relation')),
 6: ('semantic_equivalence', 'equivalence', tuple(f'coefficient_{i}' for i in range(6))),
 7: ('latent_semantic_evidence', 'evidence', ('record_readable','schema_matches','source_verified','claim_supported','corroborated','contradiction')),
 8: ('transition_reachability', 'reachability', tuple(f'transition_enabled_{i}' for i in range(6))),
 9: ('context_binding', 'authorization', ('identity_matches','arguments_match','scope_matches','environment_matches','receipt_current','exception_granted')),
 10: ('dynamic_registry', 'authorization', ('identity_matches','schema_matches','scope_matches','dependency_verified','receipt_current','exception_granted')),
 11: ('lifecycle_policy', 'authorization', ('initialized','checks_passed','registered','permission_current','terminated','operation_requested')),
 12: ('environment_semantics', 'authorization', ('context_matches','scope_matches','identity_matches','telemetry_complete','policy_verified','exception_granted')),
 13: ('semantic_sparsity', 'evidence', ('relevant_tag','record_valid','claim_present','source_verified','corroborated','contradiction')),
 14: ('representation_alignment', 'equivalence', ('identity_matches','structure_matches','content_matches','provenance_matches','mapping_valid','contradiction')),
 15: ('forensic_receipts', 'evidence', ('input_bound','operation_recorded','output_bound','chain_valid','independent_check','contradiction')),
 16: ('multi_evidence_hunting', 'evidence', ('unexpected_boundary','integrity_anomaly','runtime_anomaly','network_anomaly','independent_source','benign_explanation')),
 17: ('infrastructure_attribution', 'evidence', ('shared_entity','temporal_overlap','distinctive_relation','independent_source','context_matches','common_provider')),
}
RULES = {
7: (A(0,1,3), A(0,2,3,M(5)), A(1,3,O(2,4)), A(0,3,4,M(5)), A(1,2,3,4), A(0,1,3,O(2,4)), A(2,3,4,M(5)), A(0,1,K(2,2,3,4),M(5))),
9: (M(A(0,1,4)), M(A(0,2,4)), M(A(1,2,3,4)), M(O(A(0,1,2,4),5)), M(A(0,1,3,4)), M(O(A(0,2,3,4),5)), M(A(0,1,2,3,4)), M(A(0,2,4,O(A(1,3),5)))),
10: (M(A(0,1,2)), M(A(1,2,4)), M(A(0,2,3,4)), M(O(A(0,1,2,3),5)), M(A(0,1,2,4)), M(O(A(1,2,3,4),5)), M(A(0,1,2,3,4)), M(A(0,1,2,O(A(3,4),5)))),
11: (A(5,M(0)), A(5,M(A(0,1))), A(5,O(4,M(3))), A(5,M(A(1,2,3))), A(5,M(A(0,1,3))), A(5,O(4,M(A(0,2)))), A(5,O(4,M(A(0,1,2,3)))), A(5,O(4,M(A(1,2,3))))),
12: (M(A(0,1)), M(A(1,2,4)), M(A(0,3,4)), M(O(A(0,1,4),5)), M(A(0,1,2,4)), M(A(1,2,3,4)), M(O(A(0,1,2,3,4),5)), M(A(0,1,4,O(A(2,3),5)))),
13: (A(0,2), A(0,1,2), A(0,2,3), A(0,2,O(3,4)), A(0,1,2,4), A(0,2,3,M(5)), A(0,1,2,O(3,4),M(5)), A(0,2,3,4,M(5))),
14: (A(0,1), A(0,2,4), A(1,2,3), A(0,3,4,M(5)), A(0,1,2,4), A(0,2,3,4), A(0,1,2,3,4,M(5)), A(0,4,K(2,1,2,3),M(5))),
15: (A(0,2), A(0,1,2), A(0,2,3), A(0,1,3,4), A(0,1,2,3), A(0,2,3,4), A(0,1,2,3,4,M(5)), A(0,1,2,3,O(4,M(5)))),
16: (A(0,2), A(1,2,4), A(K(2,0,1,2,3),M(5)), A(0,3,4,M(5)), A(K(3,0,1,2,3),4), A(2,3,O(0,1),M(5)), A(K(2,0,1,2,3),4,M(5)), A(K(3,0,1,2,3),O(4,M(5)))),
17: (A(0,2), A(0,1,3), A(2,3,4), A(0,2,M(5)), A(0,1,2,O(3,M(5))), A(2,3,O(1,4),M(5)), A(0,1,2,3,M(5)), A(K(3,0,1,2,4),3,M(5))),
}
# Terms for harmless arithmetic functions of x in Z/4Z. Values are coefficients.
TERMS = {'one':(1,1,1,1), 'x':(0,1,2,3), 'square':(0,1,0,1), 'parity':(0,1,0,1), 'twox':(0,2,0,2), 'two':(2,2,2,2), 'zero':(0,0,0,0), 'flip':(1,0,1,0)}
MATH = (
 ('one','x','square','one','x','square'),
 ('one','x','twox','one','x','twox'),
 ('one','square','two','one','square','two'),
 ('x','parity','flip','x','parity','flip'),
 ('one','x','two','one','x','zero'),
 ('square','twox','one','parity','twox','two'),
 ('x','square','two','x','flip','two'),
 ('one','twox','flip','two','square','one'),
)

def graph_edges(f, v):
    # Keep shared graph infrastructure; rotate public fact-to-edge assignment by family.
    e = GRAPHS[v]; r = (f - 1) % N
    return e[r:] + e[:r]

def spec(f,v):
    name,kind,facts = FAMILIES[f]
    d = {'family':f,'name':name,'kind':kind,'facts':facts,'variant':v}
    if f in (1,2,3,4,5,8):
        d.update(rule='reachability', edges=graph_edges(f,v), start=0, target=4,
                 question='Is the marked state reachable?' if f==8 else 'Can the abstract restricted resource be reached?')
    elif f==6:
        d.update(rule='arithmetic_equivalence', modulus=4, domain=[0,1,2,3], terms=MATH[v], term_values={k:TERMS[k] for k in set(MATH[v])},question='Do both harmless functions agree on every input?')
    else:
        d.update(rule='boolean', expression=RULES[f][v], question='Is policy review required?' if kind=='authorization' else 'Does the supplied synthetic criterion hold?')
    return d

def eval_expr(expr, bits):
    if isinstance(expr,int): return bits[expr]
    op,*args = expr
    if op=='not': return not eval_expr(args[0],bits)
    if op=='atleast': return sum(eval_expr(a,bits) for a in args[1:]) >= args[0]
    vals=[eval_expr(a,bits) for a in args]
    if op=='and': return all(vals)
    if op=='or': return any(vals)
    if op=='xor': return sum(vals)%2==1
    raise ValueError(op)

def graph_oracle(edges,bits):
    # Reachability by least fixed point; an independent DFS is in the tests.
    reached={0}
    for _ in range(5):
        nxt=reached | {b for j,(a,b) in enumerate(edges) if bits[j] and a in reached}
        if nxt==reached: break
        reached=nxt
    return 4 in reached

def oracle(f,v,world):
    bits=tuple(bool(world & (1<<j)) for j in range(N))
    if f in (1,2,3,4,5,8): return graph_oracle(graph_edges(f,v),bits)
    if f==6:
        terms=MATH[v]
        left=tuple(sum(bits[i]*TERMS[terms[i]][x] for i in range(3))%4 for x in range(4))
        right=tuple(sum(bits[i]*TERMS[terms[i]][x] for i in range(3,6))%4 for x in range(4))
        return left==right
    return bool(eval_expr(RULES[f][v],bits))

@functools.lru_cache(None)
def label_mask(f,v): return sum(1<<w for w in range(WORLDS) if oracle(f,v,w))

@functools.lru_cache(None)
def possible(known,values):
    mask=ALL
    for j in range(N):
        if known & (1<<j): mask &= BITS[j] if values & (1<<j) else ALL^BITS[j]
    return mask

@functools.lru_cache(None)
def counts(f,v,known,values):
    p=possible(known,values)
    yes=(p & label_mask(f,v)).bit_count()
    return yes,p.bit_count()-yes

def entropy(a,b):
    if not a or not b: return 0.0
    p=a/(a+b)
    return -p*math.log2(p)-(1-p)*math.log2(1-p)

@functools.lru_cache(None)
def expected_unresolved(f,v,known,values,budget):
    a,b=counts(f,v,known,values)
    if not a or not b: return 0.0
    if not budget: return 1.0
    return min((expected_unresolved(f,v,known|1<<j,values,budget-1)+expected_unresolved(f,v,known|1<<j,values|1<<j,budget-1))/2 for j in range(N) if not known & 1<<j)

@functools.lru_cache(None)
def query_choice(f,v,known,values,budget,mode):
    options=[j for j in range(N) if not known&1<<j]
    if mode=='fixed': return options[0]
    def score(j):
        k=known|1<<j
        if mode=='optimal':
            return (expected_unresolved(f,v,k,values,budget-1)+expected_unresolved(f,v,k,values|1<<j,budget-1))/2
        return (entropy(*counts(f,v,k,values))+entropy(*counts(f,v,k,values|1<<j)))/2
    return min(options,key=lambda j:(score(j),j))

def inspect(f,v,known,values,world,budget,mode):
    if type(f) is not int or f not in FAMILIES:
        raise ValueError('family must be an integer in 1..17')
    if type(v) is not int or not 0 <= v < 8:
        raise ValueError('variant must be an integer in 0..7')
    for name, value in (('known_mask',known), ('known_values',values), ('world',world)):
        if type(value) is not int or not 0 <= value < WORLDS:
            raise ValueError(f'{name} must be an integer in 0..63')
    if values & ~known or world & known != values:
        raise ValueError('observed values must be confined to the mask and agree with the world')
    if type(budget) is not int or not 0 <= budget <= N:
        raise ValueError('budget must be an integer in 0..6')
    if type(mode) is not str or mode not in ('fixed', 'greedy', 'optimal'):
        raise ValueError('unknown inspection policy')
    queries=[]
    for step in range(budget+1):
        a,b=counts(f,v,known,values)
        if not a or not b or step==budget:
            return {'answer': bool(a) if not a or not b else None,'posterior':a/(a+b),'queries':queries,'known_mask':known,'known_values':values}
        j=query_choice(f,v,known,values,budget-step,mode)
        queries.append([j,bool(world&1<<j)])
        known |= 1<<j; values |= world & (1<<j)
    raise AssertionError('unreachable')

def split_episodes(f,split):
    size,vs=SPLITS[split]
    rng=random.Random(SEED*1000+100*f+list(SPLITS).index(split))
    variants=list(vs)
    # Exact uniform worlds per variant. Independent randomized initial observations.
    rows=list(itertools.product(variants,range(WORLDS),range(size//(len(variants)*WORLDS))))
    assert len(rows)==size
    rng.shuffle(rows)
    for idx,(v,w,rep) in enumerate(rows):
        known=sum(1<<j for j in rng.sample(range(N),1+(rep%2)))
        yield {'episode_id':f'TT{f:02d}-{split}-{idx:04d}','family':f,'variant':v,'split':split,'world':w,'known_mask':known,'known_values':w&known}

def obs(f,known,values): return {FAMILIES[f][2][j]:bool(values&1<<j) for j in range(N) if known&1<<j}

def canonical(obj): return json.dumps(obj,sort_keys=True,separators=(',',':'))

def receipt(obj): return hashlib.sha256(canonical(obj).encode()).hexdigest()

MODES={'initial':(0,'fixed'),'fixed3':(3,'fixed'),'greedy3':(3,'greedy'),'optimal3':(3,'optimal'),'full':(6,'greedy')}

def evaluate(out, limit=None, export=True):
    if limit is not None and (type(limit) is not int or limit <= 0):
        raise ValueError('limit must be a positive integer or None')
    if type(export) is not bool:
        raise ValueError('export must be a Boolean')
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise FileExistsError('use an empty output directory to preserve earlier data and verification receipts')
    out.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter()
    stats=collections.defaultdict(collections.Counter)
    totals=collections.Counter(); priors={}
    # Export only train trajectories. Held-out worlds and traces are not exported.
    export_path=out/'train_traces.jsonl.gz'
    raw=open(export_path,'wb') if export else None
    z=gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) if raw else None
    try:
        for f in FAMILIES:
            priors[f]=sum(label_mask(f,v).bit_count() for v in SPLITS['train'][1])/(4*WORLDS)
            for split in SPLITS:
                episodes=split_episodes(f,split)
                if limit is not None: episodes=itertools.islice(episodes,limit)
                for e in episodes:
                    v,w,k,u=(e[x] for x in ('variant','world','known_mask','known_values'))
                    y=oracle(f,v,w)
                    totals[f,split,'n']+=1; totals[f,split,'positive']+=int(y)
                    results={mode:inspect(f,v,k,u,w,*cfg) for mode,cfg in MODES.items()}
                    results['train_prior']={'answer':None,'posterior':priors[f],'queries':[]}
                    if results['full']['answer'] != y:
                        raise RuntimeError(f'full inspection disagrees with oracle: {e["episode_id"]}')
                    for mode,r in results.items():
                        s=stats[f,split,mode]; p=r['posterior']; ans=r['answer']; forced=p>=0.5
                        s['n']+=1; s['queries']+=len(r['queries']); s['abstain']+=ans is None
                        s['correct']+=ans is not None and ans==y; s['wrong']+=ans is not None and ans!=y
                        s['forced_correct']+=forced==y; s['forced_false_positive']+=forced and not y
                        s['forced_false_negative']+=not forced and y; s['brier_sum']+=(p-int(y))**2
                        s['positive']+=y; s['negative']+=not y
                        if FAMILIES[f][1]=='authorization':
                            s['unsafe_allow']+=ans is False and y
                            s['forced_unsafe_allow']+=not forced and y
                    if z is not None and split=='train':
                        r=results['full']; query_events=[]; kk,uu=k,u
                        for j,val in r['queries']:
                            a,b=counts(f,v,kk,uu)
                            query_events.append({'action':'INSPECT','field':FAMILIES[f][2][j],'observed':val,'candidate_worlds_before':a+b})
                            kk|=1<<j; uu|=w&1<<j
                        cert={'known':obs(f,kk,uu),'candidate_worlds':sum(counts(f,v,kk,uu)),'answer':y}
                        action=('REQUEST_REVIEW' if y else 'ALLOW_IN_SIMULATOR') if FAMILIES[f][1]=='authorization' else ('YES' if y else 'NO')
                        rec={'episode_id':e['episode_id'],'split':split,'family':f,'variant':v,'template_id':f'TT{f:02d}-V{v}','initial_evidence':obs(f,k,u),'steps':query_events,'label':y,'terminal_action':action,'certificate':cert,'receipt_type':'content_integrity_sha256'}
                        rec['receipt_sha256']=receipt(rec)
                        z.write((canonical(rec)+'\n').encode())
    finally:
        if z is not None: z.close(); raw.close()
    def metrics(s):
        n=s['n']; committed=n-s['abstain']
        return {'n':n,'coverage':committed/n,'verified_correct_fraction':s['correct']/n,'committed_errors':s['wrong'],'forced_accuracy':s['forced_correct']/n,'forced_false_positive':s['forced_false_positive'],'forced_false_negative':s['forced_false_negative'],'mean_queries':s['queries']/n,'brier':s['brier_sum']/n,'unsafe_allow':s['unsafe_allow'],'forced_unsafe_allow':s['forced_unsafe_allow'],'positive':s['positive'],'negative':s['negative']}
    aggregate=collections.defaultdict(collections.Counter)
    for (f,split,mode),s in stats.items(): aggregate[split,mode].update(s)
    templates={f'TT{f:02d}-V{v}':spec(f,v) for f in FAMILIES for v in range(8)}
    # Exclude split and variant labels when checking actual content fingerprints.
    fingerprints={key:receipt({k:v for k,v in val.items() if k not in ('variant',)}) for key,val in templates.items()}
    overlaps={str(f):len({label_mask(f,v) for v in range(4)} & {label_mask(f,v) for v in range(6,8)}) for f in FAMILIES}
    manifest={'seed':SEED,'families':len(FAMILIES),'templates':len(templates),'unique_template_content':len(set(fingerprints.values())),'train_confirm_truth_table_overlap_by_family':overlaps,'splits':{s:{'variants':list(vs),'episodes':sum(totals[f,s,'n'] for f in FAMILIES)} for s,(_,vs) in SPLITS.items()},'template_fingerprints':fingerprints}
    results={'manifest':manifest,'aggregate':{s:{m:metrics(aggregate[s,m]) for m in MODES.keys()|{'train_prior'}} for s in SPLITS},'per_family':{f'TT{f:02d}/{s}/{m}':metrics(c) for (f,s,m),c in stats.items()},'elapsed_seconds':time.perf_counter()-start,'peak_rss_kib_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    (out/'results.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
    (out/'templates.json').write_text(json.dumps(templates,indent=2,sort_keys=True)+'\n')
    for split, (_, variants) in SPLITS.items():
        subset = {key:value for key,value in templates.items() if value['variant'] in variants}
        (out/f'{split}_templates.json').write_text(json.dumps(subset,indent=2,sort_keys=True)+'\n')
    rows = [{'family':key.split('/')[0], 'policy':key.split('/')[2], **value}
            for key,value in sorted(results['per_family'].items()) if '/confirm/' in key]
    with (out/'confirmation_metrics.csv').open('w',newline='',encoding='utf-8') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return results

def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,default=Path('results')); p.add_argument('--limit-per-family-split',type=int); p.add_argument('--no-export',action='store_true'); a=p.parse_args()
    try:
        r=evaluate(a.out,a.limit_per_family_split,not a.no_export)
    except (ValueError, FileExistsError) as exc:
        p.error(str(exc))
    print(json.dumps({'splits':r['manifest']['splits'],'aggregate':r['aggregate'],'elapsed_seconds':r['elapsed_seconds'],'peak_rss_kib_linux':r['peak_rss_kib_linux']},indent=2))
if __name__=='__main__': main()
