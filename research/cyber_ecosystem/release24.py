"""Build the shareable model release from complete local journals and native curation."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import shutil
import tempfile

from audit24c import file_hash
from campaign24 import DESIGN, save
from finalize24 import qualification


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def controller_count(rows):
    actual={(r["split"],r["rep"],r["family"]):int(r["sums"]["n"]) for r in rows}
    expected={(s,rep,f):n for f in DESIGN["primary_families"] for s,rep,n in [
        ("dev",0,DESIGN["dev_per_family"]),
        *(("confirm",r,DESIGN["confirm_per_family_per_rep"]) for r in range(DESIGN["confirm_repetitions"]))]}
    if len(rows)!=len(actual) or actual!=expected:
        raise ValueError("incomplete native controller readouts")


def render(matrix,rare,curation):
    lines=["# Final local Inkling qualification","",
           f"All {matrix['episodes']:,} case-arm episodes completed. Private replay verified "
           f"{matrix['verified_receipts']:,} receipts across {matrix['distinct_recorded_roots']:,} worlds.",""]
    p=matrix["primary"]
    if p:
        lines+= [f"The confirmatory matched-evidence Brier difference was {p['delta']:+.5f}, "
                 f"with 95% interval [{p['ci95'][0]:+.5f}, {p['ci95'][1]:+.5f}] "
                 f"across {matrix['matched']} primary-family worlds. The calibration gate "
                 f"{'passed' if matrix['primary_gate'] else 'did not pass'}.",""]
    else:
        lines+= [f"The matched-evidence gate remained unqualified with {matrix['matched']} eligible pairs.",""]
    lines+= ["| Confirmatory arm | Cases | Brier | Log loss | Exact accuracy | Reads/case | Coverage | Input tokens | Output tokens |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    totals=defaultdict(lambda:defaultdict(float))
    for row in matrix["rows"]:
        if row["split"]=="confirm":
            for k in ("n","brier","log_loss","exact_accuracy","cost","coverage","prompt_tokens","completion_tokens"):
                totals[row["arm"]][k]+=row[k]
    for arm,m in totals.items():
        n=m["n"]
        lines.append(f"| {arm} | {int(n):,} | {m['brier']/n:.4f} | {m['log_loss']/n:.4f} | "
                     f"{m['exact_accuracy']/n:.2%} | {m['cost']/n:.2f} | {m['coverage']/n:.2%} | "
                     f"{int(m['prompt_tokens']):,} | {int(m['completion_tokens']):,} |")
    lines+= ["","| Model detector shift | False positives / negatives | Upper 95% FPR | Recall |",
             "|---|---:|---:|---:|"]
    for name,m in rare["shifts"].items():
        lines.append(f"| {name} | {m['fp']:,} / {m['fp']+m['tn']:,} | {m['fpr_wilson95'][1]:.4%} | {m['recall']:.2%} |")
    lines+= ["",f"GDK admitted {curation['admitted']:,} distinct train roots. The source mix was "
             f"{curation['bayesian_rows']:,} Bayesian trajectories and {curation['inkling_rows']:,} Inkling trajectories. "
             "Each accepted Inkling example replaces the corresponding Bayesian example.","",
             "These results concern the named synthetic graph generators and the pinned local model.",""]
    return "\n".join(lines)


def release(run,out):
    matrix=qualification(run/"matrix.sqlite",run/"steward.json")
    rare=read(run/"inkling-rare/metrics.json")
    if rare["sampled_worlds"]!=880000 or rare["distinct_public_views"]!=12 or len(rare["shifts"])!=3:
        raise ValueError("incomplete local model shift study")
    for result in rare["shifts"].values():
        if result["tn"]+result["fp"] < 200000 or result["tp"]+result["fn"] < 100:
            raise ValueError("insufficient rare-event denominators")
    lbf=read(run/"lbf-inkling/metrics.json")
    routing=read(run/"selfmodels/prefix-final.json")
    controller_count(lbf["rows"])
    controller_count(routing["rows"])
    if routing["train_episodes"]!=288:
        raise ValueError("incomplete native self-head fit")
    curation=read(run/"gdk-final/receipt.json")
    if (curation["admitted"]!=DESIGN["max_train_trajectories"] or curation["leakage_roots"] or
        curation["training_ready"] or curation["inkling_rows"] and not matrix["local_teacher"]["qualified"]):
        raise ValueError("GDK receipt did not verify")
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():
        raise FileExistsError(out)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage=Path(temp)/"release"
        stage.mkdir()
        for name,value in (("matrix",matrix),("rare",rare),("selfmodels",routing),("lbf",lbf),("gdk",curation)):
            save(stage/(name+".json"),value)
        for source,name in (("inkling-rare/freeze.json","rare-freeze.json"),
                            ("inkling-rare/readouts.jsonl","rare-readouts.jsonl"),
                            ("lbf-inkling/freeze.json","lbf-freeze.json"),
                            ("selfmodels/freeze.json","selfmodels-freeze.json")):
            shutil.copyfile(run/source,stage/name)
        for directory, prefix in (("embeddings","pooled"),("pass-probes","fixed-passes"),
                                  ("family-model-smoke","family-graph-smoke")):
            metrics = run/directory/"metrics.json"
            if metrics.is_file():
                shutil.copyfile(metrics,stage/(prefix+".json"))
                shutil.copyfile(run/directory/"freeze.json",stage/(prefix+"-freeze.json"))
        if curation["inkling_rows"]:
            src=run/"inkling-train/trajectories.jsonl"
            rows=[json.loads(line) for line in src.read_text().splitlines()]
            if len(rows)!=curation["inkling_rows"] or any(r["split"]!="train" for r in rows):
                raise ValueError("unexpected model training rows")
            shutil.copyfile(src,stage/"train-replacements.jsonl")
        (stage/"REPORT.md").write_text(render(matrix,rare,curation),encoding="utf-8",newline="\n")
        save(stage/"manifest.json",{p.name:file_hash(p) for p in stage.iterdir() if p.suffix in (".json",".jsonl")})
        stage.rename(out)


def index_release(out):
    """Add a successfully verified release to an existing campaign checkout."""
    results = Path(__file__).resolve().parent/"results"/"24c"
    if out.resolve() != results/"model-final":
        raise ValueError("the public release belongs in results/24c/model-final")
    index = results/"reproducibility.json"
    manifest = read(index)
    for name,expected in read(out/"manifest.json").items():
        path = out/name
        if path.parent != out or file_hash(path)!=expected:
            raise ValueError("invalid final release digest")
        manifest["artifacts"]["model-final/"+name]=expected
    manifest["artifacts"]["model-final/manifest.json"]=file_hash(out/"manifest.json")
    index.write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n",encoding="utf-8",newline="\n")
    report=results.parents[1]/"CAMPAIGN_24C.md"
    header,body=report.read_text(encoding="utf-8").split("\n\n",1)
    note=("The local model qualification is complete. The final report records the measured matched-budget "
          "gate, the detector's shifted recall and FPR, and the verified teacher mix. "
          "[Final Inkling results](results/24c/model-final/REPORT.md)")
    if note not in body:
        report.write_text(header+"\n\n"+note+"\n\n## Earlier campaign results\n\n"+body,
                          encoding="utf-8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--index-release",action="store_true")
    a=parser.parse_args()
    release(a.run,a.out)
    if a.index_release:
        index_release(a.out)
