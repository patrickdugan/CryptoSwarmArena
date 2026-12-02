"""Verify published checksums and optionally regenerate every training trajectory."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from export24 import one
from graphs24 import canon

RESULTS = Path(__file__).resolve().parent / "results" / "24c"


def file_hash(path):
    # Git checkouts can translate newlines in JSON artifacts.
    data = path.read_bytes()
    if path.suffix in (".json", ".jsonl"):
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def check_export(replay):
    manifest = json.loads((RESULTS / "export-manifest.json").read_text())
    hasher = hashlib.sha256()
    roots = set()
    with gzip.open(RESULTS / "trajectories.jsonl.gz", "rb") as stream:
        for line in stream:
            hasher.update(line)
            row = json.loads(line)
            if row["split"] != "train" or row["root"] in roots:
                raise ValueError("training split or root collision")
            roots.add(row["root"])
            if replay:
                regenerated = one(manifest["train_seed"], row["family_id"], row["index"])
                if canon(regenerated) != line.decode("utf-8").rstrip("\n"):
                    raise ValueError(f"training row failed regeneration at {len(roots)}")
    if len(roots) != manifest["rows"] or hasher.hexdigest() != manifest["source_sha256"]:
        raise ValueError("training archive differs from verified GDK intake")
    return len(roots)


def audit(replay):
    manifest = json.loads((RESULTS / "reproducibility.json").read_text())
    for name, expected in manifest["artifacts"].items():
        if file_hash(RESULTS / name) != expected:
            raise ValueError(f"artifact digest mismatch: {name}")
    n = check_export(replay)
    print(f"Verified {len(manifest['artifacts'])} artifacts and {n} distinct train records. Full regeneration = {replay}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true")
    audit(parser.parse_args().replay)
