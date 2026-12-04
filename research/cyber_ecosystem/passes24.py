"""Read the last token at each of the original Inkling checkpoint's three core exits."""
import argparse
from contextlib import closing
from itertools import product
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

import numpy as np

from campaign24 import save
from embedding24 import FACTORS, observation, unit
from graphs24 import digest

LOADER_SHA = "ab45c5918add6cbc27f7646755ade1d60e909e4b06e32355b65c8555804d96f4"
SIZES = {"train": 32, "dev": 16}


def prepare(loader, metadata, weights, out):
    if hashlib.sha256(loader.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != LOADER_SHA:
        raise ValueError("unexpected fixed-loop checkpoint loader")
    spec = importlib.util.spec_from_file_location("inkling_packed_loader", loader)
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    identity = native.verify_metadata(metadata)
    if native.file_sha256(weights) != native.FILE_HASHES[native.WEIGHTS]:
        raise ValueError("original checkpoint digest differs")

    # The metadata and 19 GB release shard can live on different volumes.
    # Verify the original upstream index, then resolve its sole shard locally.
    snapshot = out / "snapshot"
    snapshot.mkdir(exist_ok=True)
    for name in ("config.json", "generation_config.json"):
        (snapshot / name).write_bytes((metadata / name).read_bytes())
    index_name = "model.safetensors.index.json"
    index = json.loads((metadata / index_name).read_text())
    if set(index["weight_map"].values()) != {native.WEIGHTS}:
        raise ValueError("unexpected checkpoint index layout")
    index["weight_map"] = dict.fromkeys(index["weight_map"], str(weights.resolve()))
    (snapshot / index_name).write_text(json.dumps(index), encoding="utf-8")
    return native, identity, snapshot


def analyze(db):
    def data(split):
        rows = db.execute("SELECT y,v FROM samples WHERE split=? ORDER BY i", (split,)).fetchall()
        if len(rows) != SIZES[split]:
            raise ValueError("incomplete pass probe split")
        return (np.array([json.loads(y) for y, _ in rows]),
                np.stack([np.frombuffer(v, dtype="<f4").reshape(3, 2304) for _, v in rows]))
    y, train = data("train")
    truth, dev = data("dev")
    center = train.mean(axis=0)
    train = train - center
    dev = dev - center
    rows = []
    for j, name in enumerate(FACTORS):
        support = [int(np.sum(truth[:, j] == k)) for k in (0, 1)]
        if not all(support) or len(np.unique(y[:, j])) < 2:
            rows.append(dict(factor=name, status="insufficient support", dev_counts=support))
            continue
        correct = []
        for p in range(3):
            centroids = np.stack([unit(train[y[:, j] == k, p, :].mean(axis=0)) for k in (0, 1)])
            pred = np.argmax(dev[:, p, :] @ centroids.T, axis=1)
            correct.append(pred == truth[:, j])
        balanced = [float(np.mean([np.mean(ok[truth[:, j] == k]) for k in (0, 1)])) for ok in correct]
        # Exact paired sign flips on the held-out discordant examples. Integer
        # weights implement class-balanced accuracy without float comparisons.
        comparisons = []
        for before, after in ((0,1),(1,2)):
            gain = correct[after].astype(int)-correct[before].astype(int)
            weighted = gain*np.where(truth[:,j],support[0],support[1])
            weights = np.abs(weighted[weighted!=0]).tolist()
            observed = abs(int(weighted.sum()))
            extreme = sum(abs(sum(s*w for s,w in zip(signs,weights))) >= observed
                          for signs in product((-1,1),repeat=len(weights)))
            comparisons.append(dict(before=before+1,after=after+1,
                                    delta_balanced_accuracy=balanced[after]-balanced[before],
                                    discordant=len(weights),paired_two_sided_p=extreme/2**len(weights)))
        rows.append(dict(factor=name, dev_counts=support, balanced_accuracy_by_pass=balanced,
                         successive_comparisons=comparisons,
                         changed_decisions_1_to_3=int(np.sum(correct[0] != correct[2]))))
    return rows


def run(a):
    os.environ["HF_HUB_OFFLINE"] = "1"
    if a.accelerate_site:
        sys.path.append(str(a.accelerate_site.resolve()))
    import accelerate
    import torch
    import transformers
    from safetensors import safe_open
    from transformers import AutoTokenizer
    torch.set_num_threads(a.threads)
    a.out.mkdir(parents=True, exist_ok=True)
    native, identity, snapshot = prepare(a.loader, a.metadata, a.weights, a.out)
    plan = dict(source=digest(Path(__file__).read_text()), loader_lf_sha256=LOADER_SHA,
                checkpoint_sha256=native.FILE_HASHES[native.WEIGHTS], upstream_revision=identity["revision"],
                loop=identity["loop_config"], samples=SIZES, factors=list(FACTORS), threads=a.threads,
                transformers=transformers.__version__, torch=str(torch.__version__),accelerate=accelerate.__version__,
                readout="separate train-centered cosine centroids per pass and factor",
                contrasts="two adjacent visits per factor, paired exact sign flips; familywise Bonferroni alpha .005",
                observation_source=digest(Path(observation.__code__.co_filename).read_text()))
    freeze = a.out / "freeze.json"
    if freeze.exists():
        if json.loads(freeze.read_text()) != plan:
            raise ValueError("pass study freeze differs")
    else:
        save(freeze, plan)
    tok = AutoTokenizer.from_pretrained(a.metadata, local_files_only=True, trust_remote_code=False)
    if len(tok) != identity["unpadded_vocab_size"] or tok.eos_token_id != identity["tokenizer_eos_id"]:
        raise ValueError("unexpected local tokenizer")
    with closing(sqlite3.connect(a.out / "passes.sqlite")) as db:
        db.execute("CREATE TABLE IF NOT EXISTS samples (split TEXT,i INTEGER,y TEXT,v BLOB,tokens INTEGER,seconds REAL,PRIMARY KEY(split,i))")
        with safe_open(a.weights, framework="pt", device="cpu") as tensors:
            model, _ = native.load_model(snapshot, tensors, "cpu")
            for split, n in SIZES.items():
                for i in range(n):
                    if db.execute("SELECT 1 FROM samples WHERE split=? AND i=?", (split, i)).fetchone():
                        continue
                    prompt, labels = observation(split, i)
                    inputs = tok(prompt, add_special_tokens=False, return_tensors="pt")
                    captured = []
                    def capture(module, args, output):
                        captured.append(output[0, -1].detach().float().cpu().numpy().copy())
                    core_end = identity["loop_config"]["core_end"]
                    handle = model.model.layers[core_end - 1].register_forward_hook(capture)
                    started = time.monotonic()
                    try:
                        with torch.inference_mode():
                            model.model(input_ids=inputs["input_ids"], use_cache=False)
                    finally:
                        handle.remove()
                    vec = np.asarray(captured, dtype="<f4")
                    if vec.shape != (3, 2304) or not np.all(np.isfinite(vec)):
                        raise ValueError("unexpected core exits")
                    with db:
                        db.execute("INSERT INTO samples VALUES(?,?,?,?,?,?)",
                                   (split,i,json.dumps(labels),vec.tobytes(),inputs["input_ids"].numel(),
                                    time.monotonic()-started))
        rows = analyze(db)
        tokens, seconds = db.execute("SELECT sum(tokens),sum(seconds) FROM samples").fetchone()
    save(a.out / "metrics.json", dict(rows=rows, samples=SIZES, input_tokens=tokens,
                                     inference_seconds=seconds, readout="original weights; layer 17 final token"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("loader","metadata","weights","out"):
        parser.add_argument("--"+option, type=Path, required=True)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--accelerate-site",type=Path,help="optional local site-packages containing accelerate")
    run(parser.parse_args())
