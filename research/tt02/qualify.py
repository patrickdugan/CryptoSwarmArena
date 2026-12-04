"""Run from the checkout: python -m research.tt02.qualify --out output/tt02"""
import argparse
from collections import defaultdict
from contextlib import contextmanager
import gzip
import hashlib
import json
from pathlib import Path
import platform
import random
import resource
import subprocess
from time import perf_counter

from .audit import audit
from .checker import require
from .design import SIZES, canon, catalog, digest, episodes, label
from .environment import Session
from .lineage import allocation_index, verify_archive
from .policies import ARMS, Policy

ROOT = Path(__file__).resolve().parent


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def jsonl_sha(path):
    with gzip.open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def sources():
    return {p.name: file_sha(p) for p in sorted(ROOT.iterdir())
            if p.suffix in (".py", ".lean") or p.name == "PREREGISTRATION.md"}


def write_json(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n")


@contextmanager
def archive(path):
    with path.open("xb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as gz:
        yield lambda obj: gz.write((canon(obj) + "\n").encode())


def run_episode(ep, arm):
    budget = ep.template.width if arm == "full" else 4
    env = Session(ep, budget)
    policy = Policy(arm)
    steps = []
    while True:
        request = env.request()
        target = policy.decide(request["input"])
        env.submit({"binding": request["binding"], "action": target})
        steps.append({**request, "target": target})
        if target["kind"] != "inspect":
            return steps


def outcome(ep, steps):
    end = steps[-1]["target"]
    kind, p = end["kind"], end["p_review"]
    y = label(ep.template, ep.world)
    forced = p >= 0.5
    return {"certified": int(kind != "abstain"), "wrong": int(kind != "abstain" and (kind == "review") != y),
            "false_approvals": int(kind == "approve" and y),
            "unnecessary_reviews": int(kind == "review" and not y),
            "unnecessary_escalations": int(kind != "approve" and not y),
            "forced_correct": int(forced == y), "forced_false_approvals": int(not forced and y),
            "brier": (p-y)**2, "reads": len(steps)-1,
            "irrelevant_reads": sum(s["target"]["record"] >= ep.template.width for s in steps[:-1]),
            "context_bytes": sum(len(canon(s["input"]).encode()) for s in steps)}


def metrics(rows):
    n = len(rows)
    tot = {k: sum(row[k] for row in rows) for k in rows[0]}
    cert = tot["certified"]
    return {"n": n, "certified": cert, "coverage": cert/n,
            "conditional_error": tot["wrong"]/cert if cert else None,
            "forced_accuracy": tot["forced_correct"]/n, "brier": tot["brier"]/n,
            "mean_reads": tot["reads"]/n, "issued_reads": tot["reads"],
            "reads_per_verified": tot["reads"]/cert if cert else None,
            "generated_tokens_per_verified": 0 if cert else None, "mean_input_bytes": tot["context_bytes"]/n,
            **{k: tot[k] for k in ("false_approvals","unnecessary_escalations","unnecessary_reviews",
                                    "forced_false_approvals","irrelevant_reads")}}


def coverage_interval(class_results):
    # Equal-sized clusters. Resample entire structures, preserving both context levels.
    values = [m["coverage"] for m in class_results]
    gen = random.Random(20)
    means = sorted(sum(gen.choices(values, k=len(values)))/len(values) for _ in range(2000))
    return [means[49], means[1949]]


def qualify(out):
    require(not out.exists() or not any(out.iterdir()), "output directory must be empty")
    out.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    split_audit = audit()
    index = allocation_index(split_audit)
    source_files = sources()
    source = digest(source_files)
    groups = defaultdict(list)
    class_groups = defaultdict(list)
    padding_groups = defaultdict(list)
    elapsed = defaultdict(float)
    path = out / "training.jsonl.gz"
    templates = catalog()
    with archive(path) as save:
        for split in SIZES:
            for t in templates:
                if t.split != split:
                    continue
                cid = index["classes"][t.id]
                for ep in episodes(t):
                    for arm in ARMS:
                        tick = perf_counter()
                        steps = run_episode(ep, arm)
                        elapsed[arm] += perf_counter() - tick
                        if arm == "adaptive":
                            adaptive_targets = [s["target"] for s in steps]
                        if arm == "recurrent":
                            require(adaptive_targets == [s["target"] for s in steps],
                                    "recurrent state changed a decision")
                        row = outcome(ep, steps)
                        groups[split, arm].append(row)
                        class_groups[split, arm, cid].append(row)
                        padding_groups[split, arm, len(ep.records)-t.width].append(row)
                        if arm == "full" and split == "train":
                            save({"schema": "tt02.lineage.v1", "episode": ep.id, "split": split,
                                  "class": cid, "source_sha256": source,
                                  "allocation_sha256": index["allocation_sha256"], "steps": steps})
    verified = verify_archive(path, index, source)
    by_class = {"/".join(key): metrics(rows) for key, rows in class_groups.items()}
    summary = {}
    for (split, arm), rows in groups.items():
        require(len(rows) == 6*SIZES[split], "incomplete split")
        m = metrics(rows)
        if split == "confirmation":
            m["coverage_cluster_interval_95"] = coverage_interval(
                [metrics(v) for (s,a,_), v in class_groups.items() if s == split and a == arm])
        summary[f"{split}/{arm}"] = m
    results = {"summary": summary, "by_structure": by_class, "by_padding": {
        f"{s}/{a}/{p}": metrics(v) for (s,a,p),v in padding_groups.items()}}
    require(all(m["coverage"] == 1 for k,m in summary.items() if k.endswith("/full")), "oracle failed")
    require(all(summary[f"{s}/adaptive"] == summary[f"{s}/recurrent"] for s in SIZES),
            "state reconstruction changed predictions")
    for key, obj in (("split_audit", split_audit), ("results", results)):
        write_json(out / f"{key}.json", obj)
    commit = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, text=True).strip()
    receipt = {"schema": "tt02.qualification.v1", "source_commit": commit, "source_files": source_files,
               "source_sha256": source, "allocation_sha256": index["allocation_sha256"],
               "training_jsonl_sha256": jsonl_sha(path),
               "artifacts": {p.name: file_sha(p) for p in (path, out/"results.json", out/"split_audit.json")},
               "lineages": verified, "split_exclusions": {"development": 384, "confirmation": 384},
               "model": None, "symbolic_generated_tokens": 0, "python": platform.python_version(),
               "wall_seconds": perf_counter()-start, "policy_session_seconds": dict(elapsed),
               "peak_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "address_limit_bytes": resource.getrlimit(resource.RLIMIT_AS)[0]}
    write_json(out / "qualification.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    limit = min(x for x in (soft, hard, 6 * 1024**3) if x != resource.RLIM_INFINITY)
    resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
    result = qualify(args.out)
    print(json.dumps(result["lineages"]))


if __name__ == "__main__":
    main()
