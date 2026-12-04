"""Rare-event evaluation of a frozen table of actual deterministic Inkling predictions.

Every possible model-visible observation is measured on the local checkpoint.
The steward then scores independent cases by exact public-view lookup.
"""
import argparse
from collections import defaultdict
import itertools
import json
import math
from pathlib import Path
import random

import eval as pilot
from campaign24 import peak_bytes, roots, save
from graphs24 import digest
from inkling24 import Inkling
from qualify_24b import threshold
from rare_event import measure
from rare24c import SHIFTS

CHANNELS = ("network","permission","audit")


def view(bits):
    return dict(task="Causal detection", targets=["violation"], observations=[
        dict(source=k,origin=k,value=v) for k,v in zip(CHANNELS,bits) if v is not None])


def counts(weights, table, seed, style, missing, n):
    rng=random.Random(seed)
    result=defaultdict(lambda:[0,0])
    configurations=[(pilot.target(state,"violation"),tuple(pilot.prob(state,s,style) for s in CHANNELS))
                    for state in pilot.STATES]
    for label, probabilities in rng.choices(configurations,weights=weights,k=n):
        bits=tuple(int(rng.random()<p) for p in probabilities)
        if rng.random()<missing:
            bits=(*bits[:2],None)
        result[table[bits]][label]+=1
    return result


def run(port,out,private):
    endpoint=Inkling(port)
    keys=roots(private)
    out.mkdir(parents=True,exist_ok=True)
    plan=dict(n=220000,development={"style":"drift","missing":.20},
              shifts=[dict(name=name,style=pilot.SPLITS[s],missing=m) for name,s,_,_,m in SHIFTS],
              channels=CHANNELS,transport="native probability-decile readout",source=digest(Path(__file__).read_text()),
              min_negatives=200000,min_positives=100,ceiling=.001,dev_point_target=.00075,
              split_commitments={s:digest(v) for s,v in keys.items()},recheck_every=4)
    design_path=out/"design.json"
    if design_path.exists():
        if json.loads(design_path.read_text())!=json.loads(json.dumps(plan)):
            raise ValueError("rare design mismatch")
    else:
        save(design_path,plan)
    path=out/"readouts.jsonl"
    rows=[json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []
    seen={(tuple(r["bits"]),r["repeat"]):r for r in rows}
    table={}
    with path.open("a",encoding="utf-8") as stream:
        for i,bits in enumerate(itertools.product((0,1),(0,1),(0,1,None))):
            for repeat in range(2 if i%plan["recheck_every"]==0 else 1):
                if (bits,repeat) not in seen:
                    answer,usage=endpoint.predict(view(bits),("violation",))
                    if answer is None:
                        raise ValueError("invalid model readout")
                    row=dict(bits=bits,repeat=repeat,p=answer["violation"],**usage)
                    print(json.dumps(row),file=stream,flush=True)
                    seen[bits,repeat]=row
                p=seen[bits,repeat]["p"]
                if repeat and p!=table[bits]:
                    raise ValueError("identical model-visible input changed across repeat")
                table[bits]=p
    dev=counts(pilot.prior("drift",True),table,digest([keys["dev"],"inkling-rare"]),
               "drift",.20,plan["n"])
    cut=threshold(dev)
    freeze=dict(cut=cut,dev=measure(dev,cut),readouts=digest(sorted((str(k),v) for k,v in table.items())))
    freeze_path=out/"freeze.json"
    if freeze_path.exists():
        if json.loads(freeze_path.read_text())!=freeze:
            raise ValueError("threshold freeze mismatch")
    else:
        save(freeze_path,freeze)
    metrics={}
    for shift in plan["shifts"]:
        rng_key=digest([keys["confirm"],"inkling-rare",shift["name"]])
        hist=counts(pilot.prior(shift["style"],True),table,rng_key,shift["style"],shift["missing"],plan["n"])
        m=measure(hist,cut)
        m["fpr_pass"]=(m["tn"]+m["fp"]>=200000 and m["tp"]+m["fn"]>=100 and m["fpr_wilson95"][1]<=.001)
        metrics[shift["name"]]=m
    save(out/"metrics.json",dict(shifts=metrics,measured_requests=len(seen),distinct_public_views=len(table),
                                 sampled_worlds=4*plan["n"],peak_rss_bytes=peak_bytes(),
                                 prompt_tokens=sum(r["prompt_tokens"] for r in seen.values()),
                                 completion_tokens=sum(r["completion_tokens"] for r in seen.values())))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--private",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--port",type=int,default=18241)
    a=p.parse_args()
    run(a.port,a.out,a.private)
