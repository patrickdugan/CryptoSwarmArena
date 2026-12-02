"""Export response-only rows from a fully replayed training snapshot. Repository-local admission."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil

from .audit import audit
from .checker import require
from .design import canon, digest
from .lineage import allocation_index, read_rows, verify_archive
from .qualify import archive, file_sha, sources, write_json


def export(run, out):
    require(not out.exists(), "export destination exists")
    receipt = json.loads((run / "qualification.json").read_text())
    index = allocation_index(audit())
    source = digest(sources())
    require(receipt["source_sha256"] == source and
            receipt["allocation_sha256"] == index["allocation_sha256"], "source or split drift")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        staging = Path(temp)
        snapshot = staging / "training.jsonl.gz"
        shutil.copyfile(run / snapshot.name, snapshot)
        archive_sha = file_sha(snapshot)
        require(archive_sha == receipt["artifacts"][snapshot.name], "source archive changed")
        verified = verify_archive(snapshot, index, source)
        require(verified == receipt["lineages"], "replay receipt differs")
        product = staging / "export"
        product.mkdir()
        stream = product / "decisions.jsonl.gz"
        frames_path = product / "ldt_frames.jsonl"
        with archive(stream) as save, frames_path.open("x") as frames:
            for row in read_rows(snapshot):
                for i, step in enumerate(row["steps"]):
                    save({"root": row["episode"], "step": i, "split": row["split"],
                          "class": row["class"], "binding": step["binding"],
                          "input": step["input"], "target": step["target"],
                          "loss": {"boundary": "response_only", "field": "target", "eligible": True}})
                    # Generic HybridTRMLDT Frame. TT decisions confer no elimination soundness.
                    frame = {"id": digest([row["episode"], i]), "family": "tt02",
                             "source": "CryptoSwarmArena", "input_state": step["input"],
                             "operation": step["target"], "output_state": {},
                             "soundness_type": "unknown", "label": step["target"]["kind"],
                             "metadata": {"root": row["episode"], "step": i, "split": "train",
                                          "binding": step["binding"], "class": row["class"],
                                          "source_sha256": source, "allocation_sha256": index["allocation_sha256"]}}
                    frames.write(canon(frame) + "\n")
        manifest = {"mapping_version": "tt02.response_only.v1", "training_archive_sha256": archive_sha,
                    "source_sha256": source, "allocation_sha256": index["allocation_sha256"],
                    "stream_sha256": file_sha(stream), "frames_sha256": file_sha(frames_path), "replay": verified,
                    "held_out_exclusions": {"development": 384, "confirmation": 384}}
        write_json(product / "manifest.json", manifest)
        product.rename(out)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.run, args.out)))
