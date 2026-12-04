"""Assess the frozen local teacher gate using only paired development rows."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import statistics

from campaign24 import DESIGN


def assess(path):
    if not path.is_file():
        raise ValueError("missing evaluation journal")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        cfg = json.loads(db.execute("SELECT body FROM protocol").fetchone()[0])
        results = []
        for family in DESIGN["primary_families"]:
            cases = {}
            for i, arm, body in db.execute(
                "SELECT idx,arm,body FROM scores WHERE split='dev' AND rep=0 AND family=?",
                (family,),
            ):
                cases.setdefault(i, {})[arm] = json.loads(body)["metrics"]
            arms = {"fixed_depth", "fixed_acquisition", "adaptive"}
            complete = [v for v in cases.values() if arms <= v.keys()]
            if len(complete) < DESIGN["dev_per_family"]:
                results.append(dict(family=family, paired=len(complete), qualified=None))
                continue
            def mean(arm, key):
                return statistics.fmean(row[arm][key] for row in complete)
            def tokens(arm):
                return mean(arm, "prompt_tokens") + mean(arm, "completion_tokens")
            equal_evidence = all(r["adaptive"]["cost"] == r["fixed_acquisition"]["cost"] for r in complete)
            valid = all(r["adaptive"]["valid"] for r in complete)
            fixed_win = equal_evidence and mean("adaptive","brier") < mean("fixed_acquisition","brier")
            initial_win = tokens("adaptive") <= tokens("fixed_depth") and mean("adaptive","brier") < mean("fixed_depth","brier")
            results.append(dict(family=family, paired=len(complete), valid=bool(valid),
                                matched_evidence=equal_evidence, brier_by_arm={a:mean(a,"brier") for a in sorted(arms)},
                                mean_tokens={a:tokens(a) for a in sorted(arms)},
                                qualified=bool(valid and (fixed_win or initial_win))))
    complete = all(row["qualified"] is not None for row in results)
    return dict(teacher=cfg["model"], checkpoint=cfg["checkpoint_sha256"], families=results,
                complete=complete, qualified=all(r["qualified"] for r in results) if complete else None)


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--db",type=Path,required=True)
    print(json.dumps(assess(args.parse_args().db),indent=2))
