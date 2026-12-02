"""Scripted policies. Input consists entirely of the rule, visible record IDs/reads and budget."""
from functools import lru_cache
import json

from .design import canon

ARMS = ("initial", "record_order", "fixed", "adaptive", "recurrent", "latest_only", "full")


@lru_cache(maxsize=3)
def columns(n):
    return tuple(sum(1 << w for w in range(1 << n) if w & (1 << i)) for i in range(n))


@lru_cache(maxsize=96)
def compile_rule(rule_json):
    rule = json.loads(rule_json)
    if rule["language"] == "quorum.v1":
        n = len(rule["flags"])
        positives = sum(1 << w for w in range(1 << n) if w.bit_count() >= rule["minimum"])
    else:
        n = len(rule["edges"])
        by_node = {rule["from"]: (1 << (1 << n)) - 1}
        # The published graphs are acyclic and edges are in path order.
        for u, v, flag in rule["edges"]:
            by_node[v] = by_node.get(v, 0) | (by_node[u] & columns(n)[flag])
        positives = by_node[rule["to"]]
    return columns(n), positives


class Policy:
    """One instance per episode. Recurrent state holds the previous completion set."""
    def __init__(self, arm):
        self.arm = arm
        self.candidates = None
        self.consumed = 0

    def decide(self, obs):
        masks, positive = compile_rule(canon(obs["rule"]))
        evidence = obs["evidence"]
        candidates = (1 << (1 << len(masks))) - 1
        updates = evidence
        if self.arm == "recurrent" and self.candidates is not None:
            candidates = self.candidates
            updates = evidence[self.consumed:]
        elif self.arm == "latest_only":
            updates = evidence[-1:]
        for f, value in updates:
            if f < len(masks):
                candidates &= masks[f] if value else ~masks[f]
        if self.arm == "recurrent":
            self.candidates, self.consumed = candidates, len(evidence)
        yes = candidates & positive
        count = yes.bit_count()
        p = count / candidates.bit_count()
        stop = (self.arm == "initial" or not obs["remaining"] or
                (p in (0, 1) and self.arm != "fixed"))
        if stop:
            kind = {0: "approve", 1: "review"}.get(p, "abstain")
            return {"kind": kind, "p_review": p}
        known = {f for f, _ in evidence}
        if self.arm == "record_order":
            query = next(f for f in obs["records"] if f not in known)
        else:
            available = [f for f in range(len(masks)) if f not in known]
            query = max(available, key=lambda f: abs(2 * (yes & masks[f]).bit_count() - count))
        return {"kind": "inspect", "p_review": p, "record": query}
