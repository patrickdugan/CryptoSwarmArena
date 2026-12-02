"""Check the pinned module and reject any unapproved proof dependency."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
NAMES = {"authorization_sound","origin_dedup","budget_conserved","observable_equivalence",
         "odds_preserved","sufficient"}
ALLOWED = {"propext","Quot.sound","Classical.choice"}


def check(lean):
    def run(*args):
        return subprocess.run([lean,*args],cwd=HERE,check=True,text=True,
                              stdout=subprocess.PIPE).stdout.strip()
    version = run("--version")
    pin = (HERE/"lean-toolchain").read_text().strip().split(":v")[1]
    if not re.search(rf"version {re.escape(pin)}[,)]",version):
        raise ValueError("toolchain mismatch")
    source = (HERE/"Campaign.lean").read_text(encoding="utf-8")
    if re.search(r"\b(sorry|admit|axiom)\b",source):
        raise ValueError("unverified declaration")
    receipt = run("-DwarningAsError=true","Campaign.lean")
    deps = {k:v.split(", ") for k,v in re.findall(r"'Campaign\.(\w+)' depends on axioms: \[([^\]]+)\]",receipt)}
    if set(deps)!=NAMES or any(set(d)-ALLOWED for d in deps.values()):
        raise ValueError(receipt)
    return dict(toolchain=version,module_sha256_lf=hashlib.sha256(source.encode()).hexdigest(),
                kernel_exit=0,dependencies=deps)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--lean",default="lean")
    parser.add_argument("--receipt",type=Path)
    args=parser.parse_args()
    result=json.dumps(check(args.lean),indent=2)+"\n"
    if args.receipt:
        with args.receipt.open("x",encoding="utf-8",newline="\n") as f:
            f.write(result)
    print(result)
