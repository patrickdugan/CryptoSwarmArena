"""Kernel-check TT-01 with its pinned Lean compiler and record explicit axioms."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import resource
import subprocess
import time


MEMORY_LIMIT_BYTES = 6 * 1024**3
TIMEOUT_SECONDS = 60
EXPECTED_AXIOMS = {
    "TT01.certificate_sound": [],
    "TT01.certified_allow_safe": [],
    "TT01.Finite.mem_finRange": ["propext"],
    "TT01.Finite.consistentB_iff": ["propext", "Quot.sound"],
    "TT01.Finite.mem_candidates_iff": ["propext", "Quot.sound"],
    "TT01.Finite.checked_certificate": ["propext", "Quot.sound"],
    "TT01.Finite.checked_answer_sound": ["propext", "Quot.sound"],
    "TT01.Finite.checked_allow_safe": ["propext", "Quot.sound"],
    "TT01.Finite.empty_candidates_rejected": ["propext"],
}


def _limit_memory() -> None:
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    caps = [MEMORY_LIMIT_BYTES]
    caps.extend(limit for limit in (soft, hard) if limit != resource.RLIM_INFINITY)
    resource.setrlimit(resource.RLIMIT_AS, (min(caps), min(caps)))


def _run(command: list[str], directory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=directory,
        text=True,
        capture_output=True,
        timeout=TIMEOUT_SECONDS,
        preexec_fn=_limit_memory,
        check=False,
    )


def verify(lean: str = "lean") -> dict:
    directory = Path(__file__).resolve().parent
    source = directory / "Authorization.lean"
    pin_path = directory / "lean-toolchain"
    pin = pin_path.read_text(encoding="utf-8").strip()
    match = re.fullmatch(r"leanprover/lean4:v(\d+\.\d+\.\d+)", pin)
    if match is None:
        raise ValueError("lean-toolchain must pin an exact Lean 4 release")
    start = time.perf_counter()
    version = _run([lean, "--version"], directory)
    if version.returncode:
        raise ValueError("Lean version command failed: " + version.stderr.strip())
    expected_version = match.group(1)
    if f"version {expected_version}," not in version.stdout:
        raise ValueError(f"expected Lean {expected_version}; got {version.stdout.strip()}")
    checked = _run([lean, "-DwarningAsError=true", source.name], directory)
    output = checked.stdout + checked.stderr
    if checked.returncode:
        raise ValueError(f"Lean kernel check failed ({checked.returncode}):\n{output}")
    reports = re.findall(
        r"'([^']+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])",
        output,
    )
    actual_axioms = {
        name: sorted(value.strip() for value in axioms.split(",") if value.strip())
        for name, axioms in reports
    }
    expected_axioms = {name: sorted(values) for name, values in EXPECTED_AXIOMS.items()}
    if len(reports) != len(EXPECTED_AXIOMS) or actual_axioms != expected_axioms:
        raise ValueError("theorem or axiom inventory changed:\n" + output)
    return {
        "status": "PASS",
        "lean_toolchain": pin,
        "compiler_version": version.stdout.strip(),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "toolchain_file_sha256": hashlib.sha256(pin_path.read_bytes()).hexdigest(),
        "kernel_checked_theorems": len(EXPECTED_AXIOMS),
        "axioms_by_theorem": actual_axioms,
        "warning_as_error": True,
        "memory_limit_bytes": MEMORY_LIMIT_BYTES,
        "timeout_seconds_per_process": TIMEOUT_SECONDS,
        "elapsed_seconds": time.perf_counter() - start,
        "peak_rss_kib_linux": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "compiler_output": output,
        "scope": "Lean six-bit finite model; Python correspondence requires separate replay",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", default="lean", help="pinned Lean executable")
    parser.add_argument("--out", type=Path, default=Path("results/lean_verification.json"))
    args = parser.parse_args()
    try:
        report = verify(args.lean)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        report = {"status": "FAIL", "error": str(exc)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
