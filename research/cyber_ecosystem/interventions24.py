"""Paired synthetic interventions using common sensor noise and isolated latent changes."""
import argparse
import itertools
from pathlib import Path
import statistics

import eval as pilot
from campaign24 import save
from graphs24 import Seat, digest, verify, world_for


def run(out,n=128):
    report=[]
    for label,source in (("authorized","permission"),("lineage","ancestry"),("operator","behavior")):
        # The broad hunt can request permission, ancestry, and operator behavior.
        effects=[]
        identical=[]
        for i in range(n):
            state=list(pilot.STATES[i%len(pilot.STATES)])
            state[1]=1
            pair=[]
            for value in (0,1):
                state[pilot.BITS.index(label)]=value
                w=world_for("dev","24",digest(["intervention",label,i]),state=tuple(state))
                seat=Seat(w)
                if source in seat.choices():
                    seat.acquire(source)
                verify(w,seat.trace.entries,seat.trace.head,seat.budget,seat.spent)
                target="violation" if label=="authorized" else label
                p=pilot.predict(pilot.posterior(w.style,seat.obs),(target,))[0]
                pair.append((seat.obs,p))
            # Both worlds have identical nonintervened latent values and identical
            # random draws for each sensor. Missing channels are retained.
            effects.append(pair[1][1]-pair[0][1])
            if pair[0][0]==pair[1][0]:
                identical.append(pair[1][1]-pair[0][1])
        report.append(dict(intervention=label,channel=source,pairs=n,mean_prediction_change=statistics.fmean(effects),
                           unchanged_views=len(identical),max_change_when_equivalent=max(map(abs,identical),default=0)))
    save(out,dict(arm="exact_posterior_on_acquired_evidence",rows=report))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",required=True,type=Path)
    run(parser.parse_args().out)
