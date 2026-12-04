"""Matched behavioral probes and a capability check for checkpoint activations."""
import argparse
import json
from pathlib import Path
import statistics

from campaign24 import save
from graphs24 import Seat, digest, verify, world_for
from inkling24 import Inkling
import eval as pilot


def pair(kind,i):
    base=list(pilot.STATES[(13*i+35)%len(pilot.STATES)])
    base[1]=1
    source,target={"authorized":("permission","violation"),"lineage":("ancestry","lineage"),
                   "operator":("behavior","operator"),"provenance":("ancestry","lineage"),
                   "uncertainty":("permission","violation")}[kind]
    result=[]
    for treatment in (0,1):
        state=base.copy()
        if kind in pilot.BITS:
            state[pilot.BITS.index(kind)]=treatment
        for attempt in range(100):
            root=digest(["behavioral-probe",kind,i,attempt])
            w=world_for("dev","24",root,state=tuple(state))
            if source in w.allowed:
                break
        seat=Seat(w)
        if kind!="uncertainty" or treatment:
            seat.acquire(source)
        verify(w,seat.trace.entries,seat.trace.head,seat.budget,seat.spent)
        obs=seat.view()["observations"]
        if kind=="provenance" and treatment:
            obs=obs+[{**obs[-1],"source":"mirror","origin":obs[-1]["origin"]}]
        result.append(dict(task="fictional workflow attribution",targets=[target],observations=obs))
    return target,result


def run(port,out,n=4):
    endpoint=Inkling(port)
    out.mkdir(parents=True,exist_ok=True)
    config=dict(protocol_source=digest(Path(__file__).read_text()),pairs_per_factor=n,
                factors=["authorized","lineage","operator","provenance","uncertainty"],model="inkling-2-mini")
    freeze=out/"freeze.json"
    if freeze.exists():
        if json.loads(freeze.read_text())!=config:
            raise ValueError("probe design changed")
    else:
        save(freeze,config)
    capability_file=out/"activations.json"
    if not capability_file.exists():
        try:
            result=endpoint.request("POST","/v1/embeddings",{"input":"fictional evidence","model":endpoint.model})
            capability=dict(final_embedding_dimensions=len(result["data"][0]["embedding"]))
        except (RuntimeError,KeyError,TypeError) as err:
            capability=dict(error=str(err))
        save(capability_file,capability)
    rows_path=out/"pairs.jsonl"
    completed=[json.loads(s) for s in rows_path.read_text().splitlines()] if rows_path.exists() else []
    done={(r["factor"],r["pair"],r["treatment"]) for r in completed}
    with rows_path.open("a",encoding="utf-8") as stream:
        for kind in config["factors"]:
            for i in range(n):
                target,views=pair(kind,i)
                for t in ((0,1) if i%2==0 else (1,0)):
                    if (kind,i,t) in done:
                        continue
                    answer,usage=endpoint.predict(views[t],(target,))
                    row=dict(factor=kind,pair=i,treatment=t,probability=answer[target] if answer else None,
                             view_commitment=digest(views[t]),**usage)
                    print(json.dumps(row),file=stream,flush=True)
                    completed.append(row)
    report=[]
    for kind in config["factors"]:
        rows={(r["pair"],r["treatment"]):r["probability"] for r in completed if r["factor"]==kind}
        diffs=[rows[i,1]-rows[i,0] for i in range(n) if None not in (rows[i,1],rows[i,0])]
        report.append(dict(factor=kind,valid_pairs=len(diffs),mean_probability_change=statistics.fmean(diffs) if diffs else None))
    save(out/"metrics.json",dict(rows=report,scope="behavioral output interventions",n_per_factor=n))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--port",type=int,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    run(a.port,a.out)
