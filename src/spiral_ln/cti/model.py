"""JSON-lines policy interface for subsequent approved local Inkling-2-Mini runs.

An operator connects a local model worker to stdin/stdout. The worker receives
only the public request. No model downloads, subprocess launch or network I/O.
"""
import argparse
from copy import deepcopy
import json
import sys

from .gym import CreativeGym
from .world import DESIGN, TASKS

P = DESIGN["protocol"]
MODEL = P["planned_model"]
INSTRUCTIONS = (
    "Interpret synthetic evidence only. A query is {type: query, expr: AST}. "
    "Leaves are ['read', source, epoch]. Internal nodes are [and|or|xor, AST, AST]. "
    "Use at most three distinct leaves, at or before the current epoch. Cost is leaves+1. "
    "Consider both explanations, including shared origins and residual activity. "
    "For a terminal answer return {type: submit, family, as_of, p, assertion, decision, citations}. "
    "p is a probability; assertion is true, false or null. Cite visible receipt handles. "
    "Decisions are monitor, review or recommend_hold. A hold requires positive evidence "
    "of current harm and two approvals, and negative evidence of innocent exposure."
)


def public_view(env):
    view = env.observation()
    ids = {}
    for i, receipt in enumerate(view["evidence"]):
        handle = f"r{i}"
        ids[handle] = receipt.pop("id")
        receipt.pop("previous")
        receipt["handle"] = handle
    return view, ids


def rollout(env, generate, arm, model=MODEL):
    if model != MODEL or arm not in P["model_arms"]:
        raise ValueError("unexpected model or arm")
    if env.done or env.epoch != 0 or env._ledger:
        raise ValueError("start from a fresh case")
    # Both arms receive the same early report and tick, charged to evidence budget.
    env.step({"type": "query", "expr": ["read", "activity", 0]})
    env.step({"type": "advance"})
    limit = 1 if arm == "single_pass" else P["model_max_calls"]
    usage = {"calls": 0, "output_tokens": 0, "input_tokens": 0, "transformer_passes": 0,
             "invalid_actions": 0, "fallback": 0}
    for i in range(limit):
        view, ids = public_view(env)
        tokens = P["model_max_output_tokens_per_episode"]-usage["output_tokens"]
        if tokens <= 0:
            break
        terminal = i == limit-1 or env.remaining < 2
        depth = 1 if arm == "single_pass" else 2
        request = {"model": MODEL, "instructions": INSTRUCTIONS, "observation": view,
                   "require_submission": terminal, "max_new_tokens": tokens,
                   "weight_tied_transformer_passes": depth}
        reply = generate(request)
        if (reply.get("model") != MODEL or type(reply.get("transformer_passes")) is not int
                or reply["transformer_passes"] != depth):
            raise ValueError("checkpoint or executed transformer depth mismatch")
        for k in ("input_tokens", "output_tokens"):
            if type(reply.get(k)) is not int or reply[k] < 0:
                raise ValueError("invalid token usage")
        if not 0 < reply["output_tokens"] <= tokens:
            raise ValueError("worker exceeded decode budget or produced no tokens")
        usage["calls"] += 1
        for k in ("output_tokens", "input_tokens", "transformer_passes"):
            usage[k] += reply[k]
        action = deepcopy(reply.get("action"))
        try:
            if not isinstance(action, dict):
                raise ValueError("invalid model action")
            if action.get("type") == "submit":
                cited = action.get("citations", [])
                if not isinstance(cited, list) or any(type(c) is not str for c in cited):
                    raise ValueError("invalid receipt handles")
                action["citations"] = [ids.get(c, "unknown") for c in cited]
            elif terminal or action.get("type") not in ("query", "hypothesize"):
                raise ValueError("invalid action for this round")
            env.step(action)
        except ValueError:
            usage["invalid_actions"] += 1
        if env.done:
            break
    if not env.done:
        usage["fallback"] = 1
        env.step({"type": "submit", "family": env.family, "as_of": env.epoch, "p": .5,
                  "assertion": None, "decision": "review", "citations": []})
    return env.evaluate() | usage


def exchange(request):
    print(json.dumps(request), flush=True)
    line = sys.stdin.buffer.readline(65537)
    if not line or len(line) > 65536:
        raise ValueError("incomplete or oversized worker response")
    return json.loads(line)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=P["model_arms"], required=True)
    parser.add_argument("--family", choices=TASKS, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--split", choices=("train", "dev", "confirm"), required=True)
    args = parser.parse_args()
    gym = CreativeGym(args.family)
    gym.reset(args.seed, args.split)
    print(json.dumps({"evaluation": rollout(gym, exchange, args.arm)}))
