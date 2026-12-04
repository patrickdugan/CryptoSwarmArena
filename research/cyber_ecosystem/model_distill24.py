"""Produce GDK curation candidates from qualified local Inkling train episodes."""
import argparse
import json
import sqlite3
from pathlib import Path

from campaign24 import DESIGN, model_episode, roots, save
import eval as pilot
from export24 import enumerate_posterior
from graphs24 import canon, digest, verify, world_for
from inkling24 import Inkling
from teacher24 import assess


def export(private, matrix, port, out, limit):
    if not 0 < limit <= DESIGN["max_train_trajectories"]:
        raise ValueError("invalid candidate budget")
    gate = assess(matrix)
    if gate["qualified"] is not True:
        return dict(gate=gate, admitted=0)
    keys = roots(private)
    with sqlite3.connect(matrix.resolve().as_uri()+"?mode=ro",uri=True) as db:
        config=json.loads(db.execute("SELECT body FROM protocol").fetchone()[0])
    if config["split_commitments"] != {k:digest(v) for k,v in keys.items()}:
        raise ValueError("split custody mismatch")
    families = tuple(DESIGN["primary_families"])
    held = {digest(digest([keys[s],f,r,i])) for f in pilot.FAMILIES for s in ("dev","confirm")
            for r in range(1 if s=="dev" else DESIGN["confirm_repetitions"])
            for i in range(DESIGN["dev_per_family"] if s=="dev" else DESIGN["confirm_per_family_per_rep"])}
    endpoint=Inkling(port)
    out.mkdir(parents=True,exist_ok=True)
    freeze=out/"freeze.json"
    plan=dict(gate=gate,limit=limit,root_commitment=config["split_commitments"]["train"],
              admission="all target probabilities equal the closest available decile to the exact conditional probability",
              verifier_source=digest(Path(__file__).read_text()))
    if freeze.exists():
        if json.loads(freeze.read_text())!=plan:
            raise ValueError("existing distillation run has a different freeze")
    else:
        save(freeze,plan)
    with sqlite3.connect(out/"attempts.sqlite") as journal:
        journal.execute("CREATE TABLE IF NOT EXISTS attempts (idx INTEGER PRIMARY KEY, root TEXT UNIQUE, row TEXT, usage TEXT)")
        for i in range(limit):
            if journal.execute("SELECT 1 FROM attempts WHERE idx=?",(i,)).fetchone():
                continue
            f=families[i%len(families)]
            w=world_for("train",f,digest([keys["train"],f,"distillation",i//len(families)]))
            if w.root in held:
                raise ValueError("train/held-out root collision")
            seat,pred,usage,valid=model_episode(w,"adaptive",endpoint)
            verify(w,seat.trace.entries,seat.trace.head,seat.budget,seat.spent)
            obs=tuple(sorted({pilot.CANON[s]:v for s,v in seat.obs.items()}.items()))
            ref=enumerate_posterior(w.style,w.labels,obs)
            admitted=valid and not usage.get("abstentions") and all(abs(a-b)<=.05+1e-12 for a,b in zip(pred,ref))
            row=None
            if admitted:
                acquired=[e["event"]["source"] for e in seat.trace.entries if e["event"]["cost"]]
                row=canon(dict(root=w.root,split="train",family_id=f,teacher=gate["teacher"],
                               checkpoint=gate["checkpoint"],training_ready=False,evidence_acquisition=acquired,
                               predictions=dict(zip(w.labels,pred)),receipts=seat.trace.entries,
                               verifier_head=seat.trace.head,usage=usage,
                               summary=f"Read {', '.join(acquired)}. All reported probabilities agree with the independent verifier to one half-decile."))
            with journal:
                journal.execute("INSERT INTO attempts VALUES(?,?,?,?)",(i,w.root,row,canon(usage)))
        path=out/"trajectories.jsonl"
        tmp=path.with_suffix(".tmp")
        with tmp.open("w",encoding="utf-8",newline="\n") as stream:
            for (row,) in journal.execute("SELECT row FROM attempts WHERE row IS NOT NULL ORDER BY idx"):
                print(row,file=stream)
        tmp.replace(path)
        n=journal.execute("SELECT COUNT(row) FROM attempts").fetchone()[0]
    import hashlib
    manifest=dict(teacher=gate["teacher"],attempts=limit,admitted=n,rejected=limit-n,gate=gate,
                  source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),heldout_roots_checked=len(held))
    if not (out/"manifest.json").exists():
        save(out/"manifest.json",manifest)
    return manifest


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--private",type=Path,required=True)
    p.add_argument("--db",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--port",type=int,default=18241)
    p.add_argument("--limit",type=int,default=24)
    a=p.parse_args()
    print(json.dumps(export(a.private,a.db,a.port,a.out,a.limit),indent=2))
