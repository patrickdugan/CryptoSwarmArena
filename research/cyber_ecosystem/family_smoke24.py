"""Local Inkling transport and prediction smoke on each family-specific causal graph."""
import argparse
import json
import math
from pathlib import Path
import random
import statistics
import time

from campaign24 import save
from family_graphs24 import F, graph, states
from family_study24 import BAD_SENSOR_PROB, PRIORS, RATES, episode
from graphs24 import Trace, digest
from inkling24 import Inkling
import eval as pilot


def example(f):
    split="dev"
    seed=digest(["family-model-smoke-v1",f])
    root=digest(seed)
    rng=random.Random(seed)
    count,schedule,outputs,_=graph(f,split)
    mask=tuple(int(rng.random()<p) for p in PRIORS[:count])
    truth=dict(states(f,split))[mask]
    reliability=RATES[split][int(rng.random()<BAD_SENSOR_PROB)]
    tape=tuple(bit if rng.random()<reliability else 1-bit for bit in mask)
    initial=rng.randrange(count)
    catalog=[i for i in range(count) if i!=initial]
    catalog.remove(rng.choice(catalog))
    rng.shuffle(catalog)
    _,expected=episode(f,split,root,len(schedule),initial,catalog,tape,mask,truth,"fixed")
    origins=F[f].relations.split()+["split.relay"]
    trace=Trace()
    for turn,i in enumerate((initial,*catalog[:2])):
        trace.append(dict(channel="private_diary",visible_to=["investigator"],turn=turn,case=root,
                          origin=origins[i],value=tape[i],observed_at=len(schedule),cost=int(turn>0)))
    if trace.head!=expected or not trace.verify(trace.entries,expected) or trace.public():
        raise ValueError("family view failed independent receipt verification")
    labels=tuple(pilot.FAMILIES[f]["targets"])
    view=dict(task=pilot.FAMILIES[f]["name"],relations=origins,
              gate_semantics="Inputs use zero-based relation indices. Each gate appends one new value. "
              "both=AND, either=OR, except=left AND NOT right, one=XOR. Observations are noisy.",
              gates=schedule, targets=dict(zip(labels,outputs)),
              observations=[dict(origin=e["origin"],value=e["value"]) for e in trace.for_seat("investigator")])
    return view,labels,truth,expected


def run(port,out):
    client=Inkling(port)
    out.mkdir(parents=True,exist_ok=True)
    plan=dict(model=client.model, study="public development smoke, one fixed two-read case per family",
              sources={p:digest(Path(__file__).with_name(p).read_text()) for p in
                       ("family_smoke24.py","family_study24.py","family_graphs24.py","inkling24.py")})
    if (out/"freeze.json").exists():
        if json.loads((out/"freeze.json").read_text())!=plan: raise ValueError("family smoke freeze differs")
    else:
        save(out/"freeze.json",plan)
    path=out/"predictions.jsonl"
    rows={r["family"]:r for r in (json.loads(l) for l in path.read_text().splitlines())} if path.exists() else {}
    with path.open("a",encoding="utf-8",newline="\n") as stream:
        for f in F:
            if f in rows: continue
            view,labels,truth,head=example(f)
            started=time.monotonic()
            answer,tokens=client.predict(view,labels,allow_abstention=True)
            valid=answer is not None
            pred=[answer[k] for k in labels] if valid else [.5]*len(labels)
            row=dict(family=f,prediction=pred,valid=valid,coverage=int(valid and not answer["abstain"]),
                     brier=statistics.fmean((p-y)**2 for p,y in zip(pred,truth)),
                     log_loss=-statistics.fmean(math.log(max(1e-15,p if y else 1-p)) for p,y in zip(pred,truth)),
                     exact=int(all((p>=.5)==y for p,y in zip(pred,truth))),read_cost=2,receipt_head=head,
                     seconds=time.monotonic()-started,**tokens)
            print(json.dumps(row,sort_keys=True),file=stream,flush=True)
            rows[f]=row
    if set(rows)!=set(F): raise ValueError("unexpected family coverage")
    summary={k:sum(r[k] for r in rows.values()) for k in ("valid","coverage","read_cost","prompt_tokens","completion_tokens","seconds")}
    summary.update({k:statistics.fmean(r[k] for r in rows.values()) for k in ("brier","log_loss","exact")})
    save(out/"metrics.json",dict(n=len(rows),**summary))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    run(args.port,args.out)
