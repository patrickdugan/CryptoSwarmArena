"""Fit train-only nearest-centroid readouts to final-token Inkling embeddings."""
import argparse
import json
import math
import sqlite3
import statistics
import time
from pathlib import Path

import numpy as np

from campaign24 import save
from graphs24 import Seat, digest, verify, world_for
from inkling24 import Inkling
import eval as pilot

FACTORS = ("authorized", "lineage", "operator", "mirrored_origin", "uncertain")


def observation(split, index):
    root = digest(["24c-embedding-pilot-v1", split, index])
    w = world_for(split, "24", root)
    seat = Seat(w, 3)
    for channel in ("permission", "ancestry", "behavior"):
        if channel in seat.choices():
            seat.acquire(channel)
    verify(w, seat.trace.entries, seat.trace.head, seat.budget, seat.spent)
    evidence = seat.view()["observations"]
    mirrored = index % 2 == 1
    if mirrored:
        evidence.append({**evidence[-1], "source":"mirror", "origin":evidence[-1]["origin"]})
    for item in evidence:
        if item["source"] != "mirror":
            item["source"] = item["origin"]
    posterior = pilot.posterior(w.style,seat.obs)
    p = pilot.predict(posterior,("violation",))[0]
    from dataclasses import replace
    from graphs24 import replay_labels
    y = replay_labels(replace(w, labels=FACTORS[:3])) + (int(mirrored),int(pilot.entropy(p)>.5))
    text = "Infer the fictional operation's authorization, ancestry, operator and uncertainty. Evidence " + json.dumps(evidence,separators=(",",":"))
    return text, y


def unit(x):
    return x / max(np.linalg.norm(x), 1e-12)


def run(port, out):
    client = Inkling(port)
    out.mkdir(parents=True, exist_ok=True)
    config = dict(model=client.model,readout="nearest class centroid by cosine after training-set centering",
                  train=96,dev=64,source=digest(Path(__file__).read_text()),pooling="last",factors=FACTORS)
    if (out/"freeze.json").exists():
        if json.loads((out/"freeze.json").read_text()) != json.loads(json.dumps(config)):
            raise ValueError("existing representation study has a different freeze")
    else:
        save(out/"freeze.json",config)
    with sqlite3.connect(out/"representations.sqlite") as db:
        db.execute("CREATE TABLE IF NOT EXISTS samples (split TEXT,i INTEGER, y TEXT, vector BLOB, tokens INTEGER,seconds REAL, PRIMARY KEY(split,i))")
        for split in ("train","dev"):
            for i in range(config[split]):
                if db.execute("SELECT 1 FROM samples WHERE split=? AND i=?",(split,i)).fetchone():
                    continue
                prompt,y = observation(split,i)
                start=time.monotonic()
                data=client.request("POST","/v1/embeddings",{"input":prompt,"model":client.model,"encoding_format":"float"})
                vec=np.asarray(data["data"][0]["embedding"],dtype="<f4")
                if vec.ndim!=1 or not vec.size or not np.all(np.isfinite(vec)) or np.linalg.norm(vec)==0:
                    raise ValueError("invalid pooled embedding")
                with db:
                    db.execute("INSERT INTO samples VALUES(?,?,?,?,?,?)",
                               (split,i,json.dumps(y),vec.tobytes(),data["usage"]["prompt_tokens"],time.monotonic()-start))
        def data_for(split):
            data=db.execute("SELECT vector,y FROM samples WHERE split=? ORDER BY i",(split,)).fetchall()
            return np.stack([np.frombuffer(v,dtype="<f4") for v,y in data]),np.asarray([json.loads(y) for v,y in data])
        x,y=data_for("train")
        test,labels=data_for("dev")
        center=x.mean(axis=0)
        x=x-center
        test=test-center
        scores=[]
        for j,name in enumerate(FACTORS):
            if len(set(y[:,j]))<2 or len(set(labels[:,j]))<2:
                scores.append(dict(factor=name,status="insufficient class support"))
                continue
            vecs=[unit(x[y[:,j]==k].mean(axis=0)) for k in (0,1)]
            pred=np.argmax(test @ np.stack(vecs).T,axis=1)
            recall=[float(np.mean(pred[labels[:,j]==k]==k)) for k in (0,1)]
            scores.append(dict(factor=name,balanced_accuracy=statistics.fmean(recall),sensitivity=recall[1],
                               specificity=recall[0],positive_dev=int(labels[:,j].sum())))
        tokens,seconds=db.execute("SELECT sum(tokens),sum(seconds) FROM samples").fetchone()
    save(out/"metrics.json", dict(rows=scores,dimensions=int(x.shape[1]),prompt_tokens=tokens,
                                   inference_seconds=seconds,layer="final pooled token",train=96,dev=64))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--port",type=int,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    run(a.port,a.out)
