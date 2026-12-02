"""Audit every recorded model root and release the final aggregate once the frozen design is complete."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from campaign24 import BASE, DESIGN, MODEL_ARMS, roots, save
from graphs24 import digest
from matrix24 import summarize
from teacher24 import assess


def qualification(matrix, private):
    keys = roots(private)
    with closing(sqlite3.connect(matrix.resolve().as_uri() + "?mode=ro", uri=True)) as db:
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
        if nrows != expected:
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
        for s, rep, family, i, arm, body in db.execute("SELECT * FROM scores"):
            record = json.loads(body)
            root = record["root"]
            if heldout.get(root) != (s, rep, family, i) or arm not in MODEL_ARMS:
                raise ValueError("unexpected scored episode")
            metrics = record["metrics"]
            if len(record["head"]) != 64 or metrics["receipts"] < 1:
                raise ValueError("missing verified episode head")
            counts[root] = counts.get(root, 0) + 1
            peak = max(peak, metrics["peak_rss_bytes"])
        if set(counts) != set(heldout) or set(counts.values()) != {len(MODEL_ARMS)}:
            raise ValueError("incomplete arm coverage")
        if peak > 6 * 2**30:
            raise ValueError("simulator RSS exceeded")
    report = summarize(matrix)
    primary = report["primary"]
    report.update(episodes=nrows, distinct_heldout_roots=len(heldout), simulator_peak_rss_bytes=peak,
                  primary_gate=primary["ci95"][1] < 0 if primary is not None else None,
                  local_teacher=assess(matrix))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    save(args.out, qualification(args.db, args.private))
