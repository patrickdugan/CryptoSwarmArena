"""Use the pinned TT-01 compiler for both the historical proof and the width-generic TT-02 lemma."""
import argparse
from pathlib import Path

from research.tt01.verify_lean import _run, verify

from .checker import require
from .qualify import ROOT, file_sha, write_json


def check(lean, out):
    historical = verify(lean)
    write_json(out / "tt01.json", historical)
    proof = ROOT / "Certificate.lean"
    checked = _run([lean, "-DwarningAsError=true", proof.name], ROOT)
    expected = ["'TT02.sound' depends on axioms: [propext, Quot.sound]",
                "'TT02.empty_rejected' depends on axioms: [propext]"]
    require(checked.returncode == 0 and checked.stdout.splitlines() == expected and not checked.stderr,
            checked.stdout + checked.stderr)
    write_json(out / "tt02.json", {"compiler": historical["compiler_version"], "axioms": expected,
                                  "proof_sha256": file_sha(proof), "status": "PASS"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    check(args.lean, args.out)
