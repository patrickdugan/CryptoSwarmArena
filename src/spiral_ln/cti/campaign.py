"""Run the preregistered CPU campaign and export verified synthetic train episodes."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import resource
from time import perf_counter

from .gym import CreativeGym, digest, query_ast, query_mask
from .policies import SupervisedRouter, gain, proposal, submission
from .reference import FULL, prob
from .verification import analyst_note, verify_train
from .world import DESIGN, LAYOUTS, SOURCES, TASKS, field_mask, target, target_mask

PROTOCOL = DESIGN["protocol"]


def episode(family, split, seed, memory, arm, router=None, teach=False, export=False,
            composite=True, discount=True):
    if (export or teach) and split != "train":
        raise ValueError("held-out data cannot enter training")
    env = CreativeGym(family, PROTOCOL["evidence_budget"], memory, discount)
    initial = env.reset(seed, split)
    steps = []
    goal = target_mask(split, 1, family)
    metrics = dict(discovery_bits=0., novel_useful=0, candidates=0, revisions=0,
                   model_calls=0, output_tokens=0)
    while True:
        expr, count = proposal(env, arm, router, composite)
        metrics["candidates"] += count
        if teach:
            router.teach(env, expr)
        if expr is not None:
            before = env.belief()
            mask = query_mask(split, expr)
            info = gain(before, mask, goal)
            metrics["discovery_bits"] += info
            # Semantic novelty within the current evidence: neither a read nor its
            # complement can reproduce the composite on all compatible worlds.
            singles = [field_mask(split, t, s) for t in range(env.epoch+1) for s in SOURCES]
            novel = expr[0] != "read" and info > 1e-12 and all(
                (before & (mask ^ m)) not in (0, before) for m in singles)
            metrics["novel_useful"] += int(novel)
            relation = None
            if expr[0] != "read":
                left, right = expr[1:]
                relation = FULL ^ (query_mask(split, left) ^ query_mask(split, right))
                hypothesis = {"type": "hypothesize", "left": left, "right": right,
                              "p": prob(relation, before)}
                env.step(hypothesis)
                if export:
                    steps.append({"action": hypothesis})
            action = {"type": "query", "expr": expr}
            obs = env.step(action)[0]
            old, new = prob(goal, before), prob(goal, env.belief())
            metrics["revisions"] += int((old >= .5) != (new >= .5))
            if export:
                note = analyst_note(initial["question"], old, new, [r["id"] for r in obs["evidence"]])
                steps.append({"action": action, "response": obs["evidence"][-1],
                              "novel_useful": novel, "analysis": note})
            if relation is not None:
                revision = hypothesis | {"p": prob(relation, env.belief())}
                env.step(revision)
                if export:
                    steps.append({"action": revision})
        if env.epoch == 0:
            action = {"type": "advance"}
            env.step(action)
            steps.append({"action": action})
        elif expr is None:
            break
    final = submission(env)
    env.step(final)
    row = None
    if export:
        row = {"generator": DESIGN["version"], "root": env._case, "split": split,
               "family_id": family, "training_ready": False, "teacher": arm,
               "initial": initial, "steps": steps, "submission": final,
               "label_epoch": env.epoch, "label": target(split, env._state, env.epoch, family)}
        row["digest"] = digest(row)
        verify_train(row, env._state)
    return env.evaluate() | metrics, row


def campaign(out, smoke=False):
    out.mkdir(parents=True, exist_ok=True)
    n = 2 if smoke else PROTOCOL["episodes_per_family_per_split"]
    splits = ("train", "dev") if smoke else tuple(LAYOUTS)
    start = perf_counter()
    router = SupervisedRouter()
    for family in TASKS:
        for memory in PROTOCOL["memory_receipts"]:
            for seed in range(n):
                episode(family, "train", seed, memory, "greedy", router, teach=True)
    router.fit()
    rows = []
    train_path = out/"trajectories.jsonl"
    with train_path.open("w") as stream:
        for split in splits:
            for family in TASKS:
                for memory in PROTOCOL["memory_receipts"]:
                    settings = [(arm, True, True) for arm in PROTOCOL["arms"]]
                    if family == "CTI-13":
                        settings += [("greedy", False, True), ("greedy", True, False)]
                    for arm, comp, discount in settings:
                        sums = defaultdict(float)
                        begin = perf_counter()
                        for seed in range(n):
                            export = (split == "train" and memory == 4 and arm == "greedy"
                                      and comp and discount)
                            result, row = episode(family, split, seed, memory, arm, router,
                                                  export=export, composite=comp, discount=discount)
                            for k, v in result.items():
                                if type(v) in (int, float):
                                    sums[k] += v
                            if row:
                                stream.write(json.dumps(row, sort_keys=True, separators=(",", ":"))+"\n")
                        rows.append({"family": family, "split": split, "memory": memory, "arm": arm,
                                     "composite": comp, "discount": discount, "episodes": n,
                                     "mean": {k: round(v/n, 8) for k, v in sums.items()},
                                     "wall_s": round(perf_counter()-begin, 4)})
    result = {"design_sha256": digest(DESIGN), "episodes": sum(r["episodes"] for r in rows),
              "verified_train_rows": n*len(TASKS), "training_sha256": sha256(train_path.read_bytes()).hexdigest(),
              "fit_examples": len(router.examples), "wall_s": round(perf_counter()-start, 3),
              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "address_limit_bytes": resource.getrlimit(resource.RLIMIT_AS)[0], "rows": rows}
    (out/"metrics.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    print({k: v for k, v in campaign(args.out, args.smoke).items() if k != "rows"})
