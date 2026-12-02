"""Check the measured protocol, train export and native DataGoblin admission."""
from pathlib import Path
import hashlib
import json
import sys

from spiral_ln.cti.gym import digest
from spiral_ln.cti.world import DESIGN, TASKS


def check(directory):
    metrics = json.loads((directory/"metrics.json").read_text())
    manifest = json.loads((directory/"curated"/"manifest.json").read_text())
    protocol = DESIGN["protocol"]
    n = protocol["episodes_per_family_per_split"]
    expected = {(s, f, m, arm, comp, discount)
                for s in DESIGN["layouts"] for f in TASKS for m in protocol["memory_receipts"]
                for arm, comp, discount in ([(a, True, True) for a in protocol["arms"]] +
                    ([("greedy", False, True), ("greedy", True, False)] if f == "CTI-13" else []))}
    actual = [(r["split"], r["family"], r["memory"], r["arm"], r["composite"], r["discount"])
              for r in metrics["rows"]]
    assert set(actual) == expected and len(actual) == len(expected)
    assert metrics["episodes"] == len(expected)*n
    assert metrics["design_sha256"] == digest(DESIGN)
    assert 0 < metrics["address_limit_bytes"] <= 6*1024**3
    assert metrics["peak_rss_kib"] < 6*1024**2
    assert all(r["episodes"] == n and r["mean"]["cost"] <= protocol["evidence_budget"]
               and r["mean"]["unsupported"] == r["mean"]["denied"] == 0 for r in metrics["rows"])
    assert manifest["schema"] == "datagoblin.hillclimb.curate.v1"
    assert manifest["admitted"]["families"] == dict.fromkeys(TASKS, n)
    assert manifest["admitted"]["rows"] == metrics["verified_train_rows"] == len(TASKS)*n
    assert manifest["leakage_roots"] == 0 and not manifest["rejected"]
    assert manifest["training_ready"] is False
    sha = hashlib.sha256((directory/"trajectories.jsonl").read_bytes()).hexdigest()
    assert sha == metrics["training_sha256"] == manifest["inputs"][0]["sha256"]
    receipt = Path(__file__).with_name("campaign")/"metrics.json"
    if receipt.exists():
        frozen = json.loads(receipt.read_text())
        assert sha == frozen["training_sha256"]
        assert sha == hashlib.sha256(receipt.with_name("trajectories.jsonl").read_bytes()).hexdigest()
        admitted = json.loads(receipt.with_name("datagoblin-manifest.json").read_text())
        assert admitted["outputs"] == manifest["outputs"]
        assert [{k:v for k,v in r.items() if k != "wall_s"} for r in frozen["rows"]] == [
            {k:v for k,v in r.items() if k != "wall_s"} for r in metrics["rows"]]
    print(f'{metrics["episodes"]} episodes, {metrics["verified_train_rows"]} verified trajectories, SHA-256 {sha}')


if __name__ == "__main__":
    check(Path(sys.argv[1]))
