"""Command line: benchmark, export, or JSON-lines agent episode (no networking)."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
from .env import Environment, FAMILIES, make_case, seed_for, canonical
from .baseline import benchmark, run_reference, public_trajectory


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['bench','export','play','demo'])
    p.add_argument('--family',choices=list(FAMILIES),default='S08')
    p.add_argument('--split',choices=['train','dev','confirm'],default='confirm')
    p.add_argument('--index',type=int,default=0)
    p.add_argument('--count',type=int,default=32)
    p.add_argument('--artifact-chars',type=int,default=1_300_000)
    p.add_argument('--output',type=Path)
    p.add_argument('--render-artifacts',action='store_true',help='Return inert text pages instead of compact descriptors')
    a=p.parse_args()
    if not 1<=a.count<=10000:p.error('count must be between 1 and 10000')
    if a.mode=='bench':
        summary,rows=benchmark(a.split,a.count,artifact_chars=a.artifact_chars,render_artifacts=a.render_artifacts)
        if a.output:
            a.output.mkdir(parents=True,exist_ok=True)
            (a.output/'summary.json').write_text(canonical(summary)+'\n',encoding='utf-8')
            (a.output/'receipts.jsonl').write_text(''.join(canonical(r)+'\n' for r in rows),encoding='utf-8')
        print(json.dumps(summary,indent=2));return
    if a.mode=='export':
        if a.split!='train':p.error('trajectory exports are train-only')
        if not a.output:p.error('--output is required for export')
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open('w',encoding='utf-8') as f:
            for family in FAMILIES:
                for i in range(a.index,a.index+a.count):
                    env=run_reference(make_case(family,seed_for(a.split,i),artifact_chars=a.artifact_chars,render_artifacts=a.render_artifacts))
                    f.write(canonical(public_trajectory(env))+'\n')
        return
    case=make_case(a.family,seed_for(a.split,a.index),artifact_chars=a.artifact_chars,render_artifacts=a.render_artifacts)
    if a.mode=='demo':
        print(json.dumps(public_trajectory(run_reference(case)),indent=2));return
    env=Environment(case)
    print(canonical({'observation':env.observe()}),flush=True)
    for line in sys.stdin:
        if env.done:break
        try:response=env.step(json.loads(line))
        except (ValueError,TypeError):
            print(canonical({'error':'finite JSON action required'}),flush=True);continue
        print(canonical({'response':response,'observation':env.observe()}),flush=True)
        if env.done:break


if __name__=='__main__':main()
