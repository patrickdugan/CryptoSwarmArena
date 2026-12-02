import argparse
import json
import statistics
import time
from gym import EvidenceGym, SPLITS


def run(n):
    rows=[]
    for split in SPLITS:
        for arm in ('read_greedy','read_two_step','compositional_greedy'):
            start=time.perf_counter(); results=[]
            for seed in range(n):
                g=EvidenceGym();g.reset(seed,split)
                while not g.done:
                    g.step(g.read_lookahead_action() if arm=='read_two_step' else g.oracle_action(arm=='compositional_greedy'))
                results.append(g.evaluate())
            keys=('brier','unsupported_assertions','denied_action','spent','queries','total_reward','decision_value','posterior_entropy')
            rows.append({'split':split,'arm':arm,'episodes':n,
                         **{k:round(statistics.mean(r[k] for r in results),6) for k in keys},
                         'wall_s':round(time.perf_counter()-start,3)})
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--episodes',type=int,default=32);args=p.parse_args()
    if args.episodes <= 0: p.error('episodes must be positive')
    print(json.dumps(run(args.episodes),indent=2))
