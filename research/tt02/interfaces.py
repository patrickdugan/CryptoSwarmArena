"""Exercise the pinned upstream readers on the replayed export, with both source trees on PYTHONPATH."""
import argparse
import gzip
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .checker import require
from .qualify import file_sha, write_json


def probe(export_dir):
    from datagoblin.training_gym.rlt_gym import corpus, inkling, tasks
    from research_gym.core import frames

    manifest = json.loads((export_dir / "manifest.json").read_text())
    data = export_dir / "decisions.jsonl.gz"
    frame_file = export_dir / "ldt_frames.jsonl"
    require(file_sha(data) == manifest["stream_sha256"] and file_sha(frame_file) == manifest["frames_sha256"],
            "export digest mismatch")
    loaded = frames.read_frame_jsonl(frame_file)
    with TemporaryDirectory() as temp:
        plain = Path(temp) / "decisions.jsonl"
        with gzip.open(data, "rb") as src, plain.open("wb") as dest:
            shutil.copyfileobj(src, dest)
        for row, frame in zip(corpus.records(plain), loaded, strict=True):
            require(frame.input_state == row["input"] and frame.operation == row["target"] and
                    frame.metadata["binding"] == row["binding"], "upstream reader drift")
        try:
            tasks.validate_task(next(corpus.records(plain)))
        except ValueError as err:
            rejection = str(err)
        else:
            raise ValueError("unexpected native admission")
    require(all(f not in tasks.FAMILIES for f in ("quorum.v1", "reach.v1")), "reinspect native families")
    require(len(loaded) == manifest["replay"]["verified_steps"], "upstream count mismatch")
    return {"datagoblin_jsonl_reader_rows": len(loaded), "hybridtrmldt_frame_reader_rows": len(loaded),
            "native_rlt_task_rejection": rejection, "native_goose_ldt_admission": "unverified",
            "native_datagoblin_rlt_admission": False, "inkling_runner_default": inkling.MODEL,
            "inspected_files_sha256": {mod.__name__: file_sha(Path(mod.__file__))
                                       for mod in (corpus, tasks, inkling, frames)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    write_json(args.out, probe(args.export))
