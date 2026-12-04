"""Resumable, serial, local Inkling evaluation. One durable row per verified episode."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sqlite3
import time

from campaign24 import BASE, DESIGN, MODEL_ARMS, bootstrap, model_episode, peak_bytes, roots, score
import eval as pilot
from graphs24 import canon, digest, world_for
from inkling24 import Inkling


def run(private, db_path, port, checkpoint_sha, families):
    if len(checkpoint_sha)!=64 or any(c not in "0123456789abcdef" for c in checkpoint_sha):
        raise ValueError("provide the checkpoint SHA-256 in lowercase")
    endpoint = Inkling(port)
    keys = roots(private)
    config = dict(model=endpoint.model, checkpoint_sha256=checkpoint_sha, seed=24,
                  temperature=0, max_output_tokens=128, design=DESIGN, arms=MODEL_ARMS,
                  families=families, split_commitments={k:digest(v) for k,v in keys.items()},
                  files={f:digest((BASE/f).read_text()) for f in
                         ("matrix24.py","inkling24.py","graphs24.py","campaign24.py","eval.py")})
    db_path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS protocol (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS scores (split TEXT, rep INTEGER, family TEXT, idx INTEGER, "
                   "arm TEXT, body TEXT, PRIMARY KEY(split,rep,family,idx,arm))")
        db.execute("INSERT OR IGNORE INTO protocol VALUES(1,?)",(canon(config),))
        if db.execute("SELECT body FROM protocol").fetchone()[0]!=canon(config):
            raise ValueError("existing journal uses a different freeze")
        db.commit()
        for split,rep,n in [("dev",0,DESIGN["dev_per_family"])] + [
                ("confirm",r,DESIGN["confirm_per_family_per_rep"]) for r in range(DESIGN["confirm_repetitions"])]:
            for i in range(n):
                for family in families:
                    done={r[0] for r in db.execute("SELECT arm FROM scores WHERE split=? AND rep=? AND family=? AND idx=?",
                                                   (split,rep,family,i))}
                    if done==set(MODEL_ARMS):
                        continue
                    root=digest([keys[split],family,rep,i])
                    w=world_for(split,family,root)
                    offset=(i+rep)%len(MODEL_ARMS)
                    for arm in MODEL_ARMS[offset:]+MODEL_ARMS[:offset]:
                        if arm in done:
                            continue
                        started=time.monotonic()
                        seat,pred,tokens,valid=model_episode(w,arm,endpoint)
                        metrics=score(w,pred,seat,tokens,valid)
                        if seat.acquire("referee") is not None or seat.trace.public():
                            raise ValueError("unauthorized disclosure")
                        metrics.update(seconds=time.monotonic()-started,peak_rss_bytes=peak_bytes())
                        record=dict(root=w.root,metrics=metrics,pred=pred,head=seat.trace.head)
                        if metrics["peak_rss_bytes"]>6*2**30:
                            raise MemoryError("simulator RSS limit exceeded")
                        with db:
                            db.execute("INSERT INTO scores VALUES(?,?,?,?,?,?)",
                                       (split,rep,family,i,arm,canon(record)))
            print(f"{split} repetition {rep} complete",flush=True)


def summarize(path):
    sums=defaultdict(lambda:defaultdict(float))
    paired=defaultdict(dict)
    with sqlite3.connect(path) as db:
        config=json.loads(db.execute("SELECT body FROM protocol").fetchone()[0])
        for split,rep,family,i,arm,body in db.execute("SELECT * FROM scores"):
            metrics=json.loads(body)["metrics"]
            total=sums[split,rep,family,arm]
            total["n"]+=1
            for k,v in metrics.items():
                if k=="peak_rss_bytes":
                    total[k]=max(total[k],v)
                else:
                    total[k]+=v
            if split=="confirm" and family in DESIGN["primary_families"]:
                paired[family,rep,i][arm]=metrics
    strata=defaultdict(list)
    for (family,rep,i),arms in paired.items():
        if "adaptive" in arms and "fixed_acquisition" in arms:
            a,b=arms["adaptive"],arms["fixed_acquisition"]
            if a["cost"]==b["cost"]:
                strata[family,rep].append(a["brier"]-b["brier"])
    n=sum(map(len,strata.values()))
    return dict(freeze=config, rows=[dict(split=s,rep=r,family=f,arm=a,**v) for (s,r,f,a),v in sorted(sums.items())],
                matched=n,primary=bootstrap(list(strata.values())) if n==2*3*DESIGN["confirm_per_family_per_rep"] else None)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True,type=Path)
    p.add_argument("--private",type=Path)
    p.add_argument("--port",type=int,default=18190)
    p.add_argument("--checkpoint-sha")
    p.add_argument("--families",nargs="+",choices=pilot.FAMILIES,default=["21","24",*(k for k in pilot.FAMILIES if k not in ("21","24"))])
    p.add_argument("--summary",action="store_true")
    a=p.parse_args()
    if a.summary:
        if not a.db.is_file():
            p.error("missing journal")
        print(json.dumps(summarize(a.db),indent=2))
    elif a.private and a.checkpoint_sha:
        run(a.private,a.db,a.port,a.checkpoint_sha,a.families)
    else:
        p.error("--private and --checkpoint-sha are required to run")
