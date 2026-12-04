"""Transfer a train-only lineage readout to common-topic inference on clean synthetic notes."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import random
import statistics
import sys

from campaign24 import save
from graphs24 import digest


def run(src, train, out):
    sys.path.insert(0,str(src.resolve()/"src"))
    from stegobench.corpus import build_corpus
    buckets = defaultdict(list)
    means = []
    with gzip.open(train,"rt",encoding="utf-8") as f:
        for line in f:
            row=json.loads(line)
            if row["split"]!="train":
                raise ValueError("non-train input")
            if row["family_id"]!="04":
                continue
            p=row["predictions"]["lineage"]
            means.append(p)
            obs=next(o for o in row["observations"] if o["source"]=="module")
            buckets[obs["value"]].append(p)
    source_prior=statistics.fmean(means)
    probabilities={k:(sum(ps)+source_prior)/(1+len(ps)) for k,ps in buckets.items()}
    scores=[]
    roots=set()
    rng=random.Random(244002)
    for i in range(512):
        left=build_corpus(12,2,"24c-left",str(i))
        right=build_corpus(12,2,"24c-right",str(i))
        a=rng.choice(left)
        same=i%2==0
        b=rng.choice([t for t in right if (t.topic==a.topic)==same])
        key=digest([a.clean_text(),b.clean_text()])
        if key in roots:
            raise ValueError("duplicate pair")
        roots.add(key)
        # One public content-overlap observation, aligned to the module match.
        def signature(t):
            return set(t.sentences[0][1:])
        match=bool(signature(a)&signature(b))
        scores.append((probabilities[int(match)],int(a.topic==b.topic)))
    save(out,dict(task="shared topic from two independently drawn clean StegoBench notes",
                  seed=244002,n=len(scores),positives=sum(y for p,y in scores),source_family="04",
                  student="univariate soft-label lookup with prior smoothing",
                  source_prior=source_prior,p_given_module=probabilities,
                  brier=statistics.fmean((p-y)**2 for p,y in scores),
                  prior_brier=statistics.fmean((source_prior-y)**2 for _,y in scores),
                  accuracy=statistics.fmean((p>=.5)==y for p,y in scores),
                  pair_commitment=digest(sorted(roots))))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--export",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    run(a.repo,a.export,a.out)
