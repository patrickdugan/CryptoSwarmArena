"""SelfModels CSM-13 prefix controller over three measured local Inkling routes.

The self-head sees initial output features and predicts the value of stopping,
fixed acquisition, and confidence-triggered deliberation. Each continuation
uses a fresh context. The controller is charged for the initial call as well.
"""
import argparse
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

import eval as pilot
from campaign24 import model_episode, peak_bytes, roots, save, score
from graphs24 import canon, digest, world_for
from inkling24 import Inkling

BACKEND_REV="dbb5e50ee121d51977d016a278c56a767e1e8cb9"
ROUTES=("fixed_depth","fixed_acquisition","deliberation")
FAMILIES=("21","24")
TRAIN_N=48


def features(labels, pred, metrics):
    # Fixed feature positions across families. The initial estimate is the only
    # model result available when the prefix controller chooses a continuation.
    by_label=dict(zip(labels,pred,strict=True))
    names=(*pilot.BITS,"violation")
    return ([by_label.get(k,.5) for k in names]+[int(k in by_label) for k in names]
            +[sum(pilot.entropy(p) for p in pred)/len(pred),int(metrics["coverage"])])


def setup_backend(repo):
    rev=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
    if rev!=BACKEND_REV:
        raise ValueError("unexpected SelfModels revision")
    path=repo/"research"/"causal_self_model"
    tracked_inputs = [str(Path("research/causal_self_model") / name) for name in
                      ("csm13_anytime.py", "csm11_native_bpd.py", "csm12_depth_self_head.py")]
    subprocess.run(["git","-C",str(repo),"diff","--quiet","HEAD","--",*tracked_inputs],check=True)
    sys.path.insert(0,str(path.resolve()))
    import csm13_anytime as native
    return native


def collect(keys,port,journal):
    client=Inkling(port)
    for i in range(TRAIN_N):
        for f in FAMILIES:
            w=world_for("train",f,digest([keys["train"],"self-model-fit",f,i]))
            for route in ROUTES:
                if journal.execute("SELECT 1 FROM bank WHERE f=? AND i=? AND route=?",(f,i,route)).fetchone():
                    continue
                started = time.monotonic()
                seat,pred,tokens,valid=model_episode(w,route,client)
                m=score(w,pred,seat,tokens,valid)
                m.update(seconds=time.monotonic()-started, peak_rss_bytes=peak_bytes())
                body=dict(pred=pred,metrics=m,head=seat.trace.head,root=w.root)
                with journal:
                    journal.execute("INSERT INTO bank VALUES(?,?,?,?)",(f,i,route,canon(body)))


def fit(journal,native):
    import torch
    torch.set_num_threads(1)
    xs,ys=[],[]
    for f in FAMILIES:
        for i in range(TRAIN_N):
            rows={r:json.loads(b) for r,b in journal.execute("SELECT route,body FROM bank WHERE f=? AND i=?",(f,i))}
            if set(rows)!=set(ROUTES):
                raise ValueError("Incomplete local train bank")
            def prefix(route):
                row=rows[route]
                return features(pilot.FAMILIES[f]["targets"],row["pred"],row["metrics"])
            xs.append([prefix(r) for r in ROUTES[:2]])
            ys.append([1-rows[r]["metrics"]["brier"] for r in ROUTES])
    bank=dict(features=torch.tensor(xs,dtype=torch.float32),reward=torch.tensor(ys,dtype=torch.float32))
    return native.fit_head(bank,503)


def evaluate(matrix,native,head):
    import torch
    cases=defaultdict(dict)
    with closing(sqlite3.connect(matrix.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows=db.execute("SELECT split,rep,family,idx,arm,body FROM scores WHERE family IN ('21','24')")
        for split,rep,f,i,arm,body in rows:
            if arm in ROUTES:
                cases[split,rep,f,i][arm]=json.loads(body)
    sums=defaultdict(lambda:defaultdict(float))
    for (split,rep,f,i),rows in cases.items():
        if set(rows)!=set(ROUTES):
            continue
        if len({r["root"] for r in rows.values()}) != 1:
            raise ValueError("recorded potential outcomes refer to different worlds")
        first=rows[ROUTES[0]]
        x=torch.tensor([features(pilot.FAMILIES[f]["targets"],first["pred"],first["metrics"])],dtype=torch.float32)
        q=native.forecast(head,x)[0]
        # Native CSM-13 prefix policy maximizes forecast minus price per stage.
        j=int((q-native.COST*torch.arange(len(ROUTES))).argmax())
        selected=rows[ROUTES[j]]["metrics"]
        total=sums[split,rep,f]
        total["n"]+=1
        total["route_"+ROUTES[j]]+=1
        for k in ("brier","log_loss","exact_accuracy","coverage","valid","graph_edge_errors",
                  "graph_edges","cost","collateral","missed_cost"):
            total[k]+=selected[k]
        for k in ("prompt_tokens","completion_tokens","seconds","receipts"):
            total[k]+=selected[k]+(first["metrics"][k] if j else 0)
        total["peak_rss_bytes"] = max(total["peak_rss_bytes"], selected["peak_rss_bytes"],
                                      first["metrics"]["peak_rss_bytes"])
    return [dict(split=s,rep=r,family=f,sums=dict(v)) for (s,r,f),v in sorted(sums.items())]


def run(a):
    out=a.out
    out.mkdir(parents=True,exist_ok=True)
    keys=roots(a.private)
    native=setup_backend(a.selfmodels)
    with closing(sqlite3.connect(a.matrix.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        model=json.loads(db.execute("SELECT body FROM protocol").fetchone()[0])
    if model["split_commitments"]!={k:digest(v) for k,v in keys.items()}:
        raise ValueError("split commitments differ")
    plan=dict(upstream_revision=BACKEND_REV,model=model["checkpoint_sha256"],routes=list(ROUTES),
              families=list(FAMILIES),train_per_family=TRAIN_N,price=native.COST,
              implementation=digest(Path(__file__).read_text()),dataset=model["split_commitments"])
    if (out/"freeze.json").exists():
        if json.loads((out/"freeze.json").read_text())!=plan:
            raise ValueError("self-head design differs")
    else:
        save(out/"freeze.json",plan)
    with closing(sqlite3.connect(out/"train-bank.sqlite")) as journal:
        journal.execute("CREATE TABLE IF NOT EXISTS bank(f TEXT,i INTEGER,route TEXT,body TEXT,PRIMARY KEY(f,i,route))")
        if not a.score_only:
            collect(keys,a.port,journal)
        head=fit(journal,native)
        result=evaluate(a.matrix,native,head)
        train_count=journal.execute("SELECT COUNT(*) FROM bank").fetchone()[0]
    save(a.receipt,dict(backend=BACKEND_REV,train_episodes=train_count,rows=result,
                         mode="offline routing of recorded Inkling potential outcomes; paid initial call"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--selfmodels",type=Path,required=True)
    p.add_argument("--private",type=Path,required=True)
    p.add_argument("--matrix",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--port",type=int,default=18241)
    p.add_argument("--score-only",action="store_true")
    run(p.parse_args())
