"""Local Inkling readout of native LBF-20N public support and compressed origin masks."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import time

from campaign24 import DESIGN, peak_bytes, roots, save, score
from graphs24 import Seat, canon, digest, world_for
from inkling24 import Inkling
from lbf24 import ORIGINS, SOURCE_SHA, SupportMemory
import eval as pilot


def run(args):
    keys=roots(args.private)
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(args.matrix.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        config=json.loads(db.execute("SELECT body FROM protocol").fetchone()[0])
    if config["split_commitments"]!={k:digest(v) for k,v in keys.items()}:
        raise ValueError("split custody mismatch")
    memory=SupportMemory(args.source)
    plan=dict(model=config["checkpoint_sha256"],lbf_sha=SOURCE_SHA,split_commitments=config["split_commitments"],
              source=digest(Path(__file__).read_text()),families=DESIGN["primary_families"],
              reads=2,origin_memory_bits=2*len(ORIGINS),acquisition="fixed")
    if (out/"freeze.json").exists():
        if json.loads((out/"freeze.json").read_text())!=plan:
            raise ValueError("LBF study freeze mismatch")
    else:
        save(out/"freeze.json",plan)
    client=Inkling(args.port)
    with closing(sqlite3.connect(out/"episodes.sqlite")) as journal:
        journal.execute("CREATE TABLE IF NOT EXISTS scores(split TEXT,rep INTEGER,f TEXT,i INTEGER,body TEXT,PRIMARY KEY(split,rep,f,i))")
        phases=[("dev",0,48)]+[("confirm",r,128) for r in range(3)]
        for split,rep,n in phases:
            for i in range(n):
                for f in DESIGN["primary_families"]:
                    key=(split,rep,f,i)
                    if journal.execute("SELECT 1 FROM scores WHERE split=? AND rep=? AND f=? AND i=?",key).fetchone():
                        continue
                    w=world_for(split,f,digest([keys[split],f,rep,i]))
                    seat=Seat(w,2)
                    while choices:=seat.choices():
                        seat.acquire(choices[0])
                    # Per-origin two-bit masks encode unseen, observed zero, or observed one.
                    # Repeated observations from the same origin occupy a single position.
                    masks=dict.fromkeys(ORIGINS,0)
                    for source,value in seat.obs.items():
                        masks[pilot.CANON[source]]=1<<value
                    view=dict(task=pilot.FAMILIES[f]["name"],targets=w.labels,
                              known_origin_values={s:m.bit_length()-1 for s,m in masks.items() if m},
                              feasible_values={k:[v for v in (0,1) if mask & (1<<v)]
                                               for k,mask in memory.project(seat.obs,w.labels).items()})
                    start=time.monotonic()
                    ans,tokens=client.predict(view,w.labels,allow_abstention=True)
                    pred=[ans[k] for k in w.labels] if ans else [.5]*len(w.labels)
                    tokens["abstentions"]=int(ans["abstain"]) if ans else 0
                    m=score(w,pred,seat,tokens,ans is not None)
                    m["seconds"]=time.monotonic()-start
                    m["peak_rss_bytes"]=peak_bytes()
                    if m["peak_rss_bytes"] > 6*2**30:
                        raise MemoryError("simulator RSS limit exceeded")
                    row = dict(metrics=m, predictions=pred, receipts=seat.trace.entries,
                               head=seat.trace.head, root=w.root)
                    with journal:
                        journal.execute("INSERT INTO scores VALUES(?,?,?,?,?)",(*key,canon(row)))
        from collections import defaultdict
        totals=defaultdict(lambda:defaultdict(float))
        for split,rep,f,body in journal.execute("SELECT split,rep,f,body FROM scores"):
            sums=totals[split,rep,f]
            sums["n"]+=1
            for k,v in json.loads(body)["metrics"].items():
                if k == "peak_rss_bytes":
                    sums[k] = max(v,sums[k])
                else:
                    sums[k]+=v
    save(out/"metrics.json",dict(rows=[dict(split=s,rep=r,family=f,sums=dict(v))
                                      for (s,r,f),v in sorted(totals.items())]))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--matrix",type=Path,required=True)
    p.add_argument("--private",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--port",type=int,default=18241)
    run(p.parse_args())
