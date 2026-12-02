"""Admit verified train trajectories through DataGoblin's native GDK curator."""
import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile

from audit24c import RESULTS
from campaign24 import DESIGN, save
from export24 import enumerate_posterior
import eval as pilot
from graphs24 import canon, digest, verify, world_for

REVISION = "1661b14bd63d2ce47db8d912b24407343a7c22b1"
MODULE = "src/datagoblin/hillclimb/curate.py"


def backend(repo):
    rev = subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
    if rev != REVISION:
        raise ValueError("unexpected DataGoblin revision")
    subprocess.run(["git","-C",str(repo),"diff","--quiet","HEAD","--",MODULE],check=True)
    spec = importlib.util.spec_from_file_location("cyber24_gdk_curate",repo/MODULE)
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    return native


def check_candidate(row, original, seed, gate):
    family, index = original["family_id"], original["index"]
    w = world_for("train",family,digest([seed,family,"distillation",index]))
    if (row["root"] != w.root or row["family_id"] != family or row["split"] != "train" or
        row["training_ready"] is not False or row["teacher"] != gate["teacher"] or
        row["checkpoint"] != gate["checkpoint"]):
        raise ValueError("model candidate identity differs")
    events = [entry["event"] for entry in row["receipts"]]
    acquired = [event["source"] for event in events if event["cost"]]
    verify(w,row["receipts"],row["verifier_head"],DESIGN["acquisition_budget"],len(acquired))
    if acquired != row["evidence_acquisition"] or row["usage"].get("abstentions",0):
        raise ValueError("candidate acquisition or abstention differs")
    seen = tuple(sorted({pilot.CANON[e["source"]]:e["value"] for e in events}.items()))
    expected = enumerate_posterior(w.style,w.labels,seen)
    pred = row["predictions"]
    if (set(pred) != set(w.labels) or
        any(pred[k] not in [i/10 for i in range(11)] or abs(pred[k]-p) > .05+1e-12
            for k,p in zip(w.labels,expected))):
        raise ValueError("candidate prediction fails independent verifier")


def run(repo, out, candidates=None, matrix=None):
    native = backend(repo)
    manifest = json.loads((RESULTS/"export-manifest.json").read_text())
    overrides = {}
    gate = None
    if candidates is not None:
        from teacher24 import assess
        gate = assess(matrix)
        if gate["qualified"] is not True:
            raise ValueError("local model teacher did not qualify")
        for line in candidates.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["root"] in overrides:
                raise ValueError("duplicate candidate root")
            overrides[row["root"]] = row
    replacements = len(overrides)
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        source = Path(temp)/"trajectories.jsonl"
        archive_hash = hashlib.sha256()
        with gzip.open(RESULTS/"trajectories.jsonl.gz","rb") as archive, source.open("wb") as stream:
            for raw in archive:
                archive_hash.update(raw)
                if overrides:
                    original = json.loads(raw)
                    if candidate := overrides.pop(original["root"],None):
                        check_candidate(candidate,original,manifest["train_seed"],gate)
                        raw = (canon(candidate)+"\n").encode()
                stream.write(raw)
        if archive_hash.hexdigest() != manifest["source_sha256"] or overrides:
            raise ValueError("source archive or candidate roots differ")
        result = native.curate([source],out/"curated",max_per_root=1)
    n = result["admitted"]["rows"]
    if (n != manifest["rows"] or n != result["admitted"]["roots"] or n > DESIGN["max_train_trajectories"]
        or result["leakage_roots"] or result["rejected"] or result["training_ready"]):
        raise ValueError("unexpected native curation receipt")
    receipt = dict(gdk_revision=REVISION,admitted=n,distinct_train_roots=n,bayesian_rows=n-replacements,
                   inkling_rows=replacements,outputs=result["outputs"],leakage_roots=result["leakage_roots"],
                   training_ready=result["training_ready"],gate=gate)
    save(out/"receipt.json",receipt)
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--datagoblin",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--candidates",type=Path)
    parser.add_argument("--matrix",type=Path)
    args = parser.parse_args()
    if args.candidates is not None and args.matrix is None:
        parser.error("--candidates requires --matrix")
    print(json.dumps(run(args.datagoblin,args.out,args.candidates,args.matrix),indent=2))
