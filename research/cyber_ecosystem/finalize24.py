"""Audit every recorded model root and release the final aggregate once the frozen design is complete."""
import argparse
from contextlib import closing
from itertools import permutations
import json
import math
from pathlib import Path
import sqlite3

from campaign24 import BASE, DESIGN, MODEL_ARMS, roots, save, score
from graphs24 import Seat, digest, world_for
from matrix24 import summarize
from teacher24 import assess


def replay_record(w, arm, record):
    """Recover the entire authorized read sequence committed by a model episode."""
    m = record["metrics"]
    budget = DESIGN["acquisition_budget"]
    if type(m["cost"]) is not int or not 0 <= m["cost"] <= budget or record["root"] != w.root:
        raise ValueError("root or investigation cost differs")
    if (len(record["pred"]) != len(w.labels) or
        any(p not in [k/10 for k in range(11)] for p in record["pred"]) or m["valid"] not in (0,1)):
        raise ValueError("model readout differs from its frozen grammar")
    for field in ("completion_tokens","prompt_tokens"):
        if type(m[field]) is not int or m[field] < 0:
            raise ValueError("invalid measured token count")
    if arm == "fixed_depth" and m["cost"]:
        raise ValueError("initial-only arm purchased evidence")
    initial = Seat(w,budget)
    paths = permutations(initial.choices(),m["cost"])
    if arm == "fixed_acquisition":
        sequence = []
        while choices := initial.choices():
            sequence.append(choices[0])
            initial.acquire(choices[0])
        paths = [sequence]
    verified = 0
    for path in paths:
        seat = Seat(w,budget)
        if not all(seat.acquire(s) is not None for s in path) or seat.trace.head != record["head"]:
            continue
        if seat.trace.public() or seat.acquire("referee") is not None:
            raise ValueError("receipt replay allowed unauthorized disclosure")
        usage = {k:m[k] for k in ("prompt_tokens","completion_tokens","abstentions") if k in m}
        rebuilt = score(w,record["pred"],seat,usage,m["valid"])
        for key, value in rebuilt.items():
            if key in ("brier","log_loss"):
                if math.isclose(value,m[key],rel_tol=0,abs_tol=1e-12):
                    continue
            if value != m[key]:
                raise ValueError(f"recomputed metric differs: {key}")
        verified += 1
    if verified != 1:
        raise ValueError("receipt head did not identify exactly one authorized history")
    return m["receipts"]


def qualification(matrix, private, interim=False):
    keys = roots(private)
    with closing(sqlite3.connect(":memory:")) as db:
        with closing(sqlite3.connect(matrix.resolve().as_uri() + "?mode=ro", uri=True)) as source:
            source.backup(db, pages=128)
        config = json.loads(db.execute("SELECT body FROM protocol WHERE id=1").fetchone()[0])
        if config["split_commitments"] != {s: digest(k) for s, k in keys.items()}:
            raise ValueError("private split commitments differ")
        if set(config["arms"]) != set(MODEL_ARMS) or config["design"] != DESIGN:
            raise ValueError("journal design differs")
        if any(digest((BASE / name).read_text()) != expected for name, expected in config["files"].items()):
            raise ValueError("frozen implementation differs")
        import eval as pilot
        if sorted(config["families"]) != sorted(pilot.FAMILIES):
            raise ValueError("the full campaign requires every family")
        phases = [("dev", 0, DESIGN["dev_per_family"])] + [
            ("confirm", r, DESIGN["confirm_per_family_per_rep"]) for r in range(DESIGN["confirm_repetitions"])]
        heldout = {}
        expected = sum(n for _, _, n in phases) * len(pilot.FAMILIES) * len(MODEL_ARMS)
        nrows = db.execute("SELECT count(*) FROM scores").fetchone()[0]
        if nrows != expected and not interim:
            raise ValueError(f"incomplete model journal: {nrows} / {expected}")
        for split, rep, n in phases:
            for f in pilot.FAMILIES:
                for i in range(n):
                    world = digest(digest([keys[split], f, rep, i]))
                    if world in heldout:
                        raise ValueError("reused held-out world")
                    heldout[world] = (split, rep, f, i)
        counts = {}
        peak = 0
        receipts = 0
        for s, rep, family, i, arm, body in db.execute("SELECT * FROM scores ORDER BY split,rep,family,idx,arm"):
            record = json.loads(body)
            root = record["root"]
            if heldout.get(root) != (s, rep, family, i) or arm not in MODEL_ARMS:
                raise ValueError("unexpected scored episode")
            metrics = record["metrics"]
            w = world_for(s,family,digest([keys[s],family,rep,i]))
            receipts += replay_record(w,arm,record)
            counts[root] = counts.get(root, 0) + 1
            peak = max(peak, metrics["peak_rss_bytes"])
        if not interim and (set(counts) != set(heldout) or set(counts.values()) != {len(MODEL_ARMS)}):
            raise ValueError("incomplete arm coverage")
        if peak > 6 * 2**30:
            raise ValueError("simulator RSS exceeded")
    audit = dict(verified_histories=nrows, verified_receipts=receipts, observed_unauthorized_disclosures=0,
                 required_episodes=expected, distinct_recorded_roots=len(counts), simulator_peak_rss_bytes=peak)
    if interim:
        return dict(**audit, status="interim journal replay", checkpoint_sha256=config["checkpoint_sha256"])
    report = summarize(matrix)
    primary = report["primary"]
    report.update(**audit, episodes=nrows, distinct_heldout_roots=len(heldout),
                  primary_gate=primary["ci95"][1] < 0 if primary is not None else None,
                  local_teacher=assess(matrix))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--interim-replay", action="store_true")
    args = parser.parse_args()
    save(args.out, qualification(args.db, args.private, args.interim_replay))
