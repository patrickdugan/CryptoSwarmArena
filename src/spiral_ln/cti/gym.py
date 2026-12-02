"""Finite evidence query language, persistent case ledger and exact submission gate."""
from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
import json
import math
import random

from .reference import FULL, N, entropy, prob
from .world import DESIGN, EPOCHS, HYPOTHESES, LAYOUTS, ORIGINS, SOURCES, TASKS, field_mask, target_mask


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode()).hexdigest()


def query_ast(expr, now):
    """Accept JSON prefix expressions with at most three distinct time-scoped leaves."""
    leaves = []
    def visit(node, depth):
        if depth > 2 or not isinstance(node, (list, tuple)) or len(node) != 3:
            raise ValueError("expected a bounded three-element query")
        op, left, right = node
        if op == "read":
            if left not in SOURCES or type(right) is not int or not 0 <= right <= now:
                raise ValueError("invalid source or evidence time")
            leaves.append((left, right))
            return op, left, right
        if op not in ("and", "or", "xor"):
            raise ValueError("unknown operator")
        a, b = sorted((visit(left, depth+1), visit(right, depth+1)))
        return op, a, b
    ast = visit(expr, 0)
    if len(set(leaves)) != len(leaves) or len(leaves) > 3:
        raise ValueError("expected at most three distinct source-time pairs")
    return ast, leaves


@lru_cache(maxsize=65536)
def query_mask(split, ast):
    op, a, b = ast
    if op == "read":
        return field_mask(split, b, a)
    left, right = query_mask(split, a), query_mask(split, b)
    if op == "and":
        return left & right
    if op == "or":
        return left | right
    return left ^ right


def restrict(belief, mask, value):
    return belief & (mask if value else FULL ^ mask)


def measure(belief, target):
    return entropy(prob(target, belief))


class CreativeGym:
    def __init__(self, family="CTI-13", budget=12, memory=4, discount=True):
        if family not in TASKS or type(memory) is not int or memory < 1:
            raise ValueError("invalid task family or memory")
        if type(budget) is not int or budget < 0:
            raise ValueError("invalid budget")
        self.family, self.budget, self.memory, self.discount = family, budget, memory, discount
        self.done = True

    def reset(self, seed=0, split="train"):
        if split not in LAYOUTS:
            raise ValueError("unknown split")
        self._seed = seed
        self._initial_family = self.family
        self._events = []
        self._split = split
        self._state = random.Random(f"{split}:{seed}").randrange(N)
        self._case = digest([DESIGN["version"], split, seed])
        self._ledger = []
        self._asked = set()
        self._hypotheses = []
        self._hypothesis_errors = []
        self._uncertified = 0
        self.epoch = 0
        self.remaining = self.budget
        self.done = False
        self._result = None
        return self.observation()

    def focus(self, family):
        if self.done or family not in TASKS:
            raise ValueError("cannot change focus")
        self.family = family
        self._events.append({"focus": family})
        return self.observation()

    def observation(self):
        return {"family": self.family, "question": TASKS[self.family], "epoch": self.epoch,
                "catalog": {key: list(val) for key, val in ORIGINS.items()},
                "hypotheses": list(HYPOTHESES[self.family]),
                "dependency_edges": deepcopy(LAYOUTS[self._split]),
                "remaining_budget": self.remaining, "memory": self.memory,
                "evidence": deepcopy(self._ledger[-self.memory:]), "hypothesis_log": deepcopy(self._hypotheses[-self.memory:]), "done": self.done}

    def belief(self, citations=None):
        """Evaluator only. Certificates must name available receipts of this case."""
        available = {r["id"]: r for r in self._ledger[-self.memory:]}
        if citations is None:
            citations = list(available)
        if (not isinstance(citations, list) or any(type(i) is not str or i not in available for i in citations)
                or len(citations) != len(set(citations))):
            raise ValueError("unknown, forgotten or duplicated evidence")
        belief = FULL
        for i in citations:
            record = available[i]
            ast, _ = query_ast(record["expr"], record["issued"])
            belief = restrict(belief, query_mask(self._split, ast), record["value"])
        return belief

    def checkpoint(self):
        """Evaluator-only JSON state. Reconstruct the case from successful actions."""
        data = {"version": DESIGN["version"], "seed": self._seed, "split": self._split,
                "initial_family": self._initial_family, "budget": self.budget,
                "memory": self.memory, "discount": self.discount, "events": deepcopy(self._events)}
        return {**data, "digest": digest(data)}

    @classmethod
    def restore(cls, checkpoint):
        data = dict(checkpoint)
        checksum = data.pop("digest", None)
        if checksum != digest(data) or data["version"] != DESIGN["version"]:
            raise ValueError("checkpoint version or integrity failure")
        env = cls(data["initial_family"], data["budget"], data["memory"], data["discount"])
        env.reset(data["seed"], data["split"])
        for event in data["events"]:
            if "focus" in event:
                env.focus(event["focus"])
            else:
                env.step(event["action"])
        return env

    def step(self, action):
        result = self._apply(action)
        self._events.append({"action": deepcopy(action)})
        return result

    def _apply(self, action):
        if self.done:
            raise RuntimeError("episode ended")
        if not isinstance(action, dict):
            raise ValueError("expected action")
        kind = action.get("type")
        if kind == "hypothesize":
            # A prediction is a falsifiable relationship between two record
            # expressions. Logging it gives the policy no evaluator feedback.
            if len(self._hypotheses) >= 12:
                raise ValueError("hypothesis limit reached")
            first, _ = query_ast(action.get("left"), self.epoch)
            second, _ = query_ast(action.get("right"), self.epoch)
            p = action.get("p")
            if first == second or type(p) not in (int, float) or not 0 <= p <= 1:
                raise ValueError("expected competing record expressions and a probability")
            equal = FULL ^ (query_mask(self._split, first) ^ query_mask(self._split, second))
            actual = bool(equal & (1 << self._state))
            self._hypothesis_errors.append((p-actual)**2)
            self._uncertified += int(p in (0, 1) and prob(equal, self.belief()) != p)
            self._hypotheses.append({"left": first, "right": second, "p": p,
                                     "epoch": self.epoch, "after_queries": len(self._ledger)})
            return self.observation(), 0, False, {}
        if kind == "advance":
            if self.epoch == EPOCHS[-1]:
                raise ValueError("end of timeline")
            self.epoch += 1
            return self.observation(), 0, False, {}
        if kind == "submit":
            return self._submit(action)
        if kind != "query":
            raise ValueError("unknown action")
        ast, leaves = query_ast(action.get("expr"), self.epoch)
        cost = len(leaves) + 1 if self.discount else 2 * len(leaves)
        if cost > self.remaining or ast in self._asked:
            raise ValueError("unaffordable or repeated evidence query")
        mask = query_mask(self._split, ast)
        value = bool(mask & (1 << self._state))
        previous = self._ledger[-1]["id"] if self._ledger else self._case
        receipt = {"expr": json.loads(json.dumps(ast)), "issued": self.epoch,
                   "origins": sorted({o for k, _ in leaves for o in ORIGINS[k]}),
                   "value": value, "cost": cost, "previous": previous}
        receipt["id"] = digest(receipt)
        self._ledger.append(receipt)
        self._asked.add(ast)
        self.remaining -= cost
        return self.observation(), -.01 * cost, False, {}

    def _submit(self, action):
        p, claim = action.get("p"), action.get("assertion")
        decision = action.get("decision")
        if type(p) not in (int, float) or not math.isfinite(p) or not 0 <= p <= 1:
            raise ValueError("invalid forecast")
        if claim is not None and type(claim) is not bool:
            raise ValueError("expected signed claim or abstention")
        if decision not in ("review", "monitor", "recommend_hold"):
            raise ValueError("unknown simulated decision")
        context = (action.get("family") == self.family and type(action.get("as_of")) is int
                   and action["as_of"] == self.epoch)
        try:
            cited = action.get("citations", [])
            proof = self.belief(cited) if context and isinstance(cited, list) else 0
        except ValueError:
            proof = 0
        goal = target_mask(self._split, self.epoch, self.family)
        supported = bool(proof) and (claim is None or restrict(proof, goal, not claim) == 0)
        gate = target_mask(self._split, self.epoch, "CTI-11")
        denied = decision == "recommend_hold" and (not proof or bool(proof & ~gate))
        effective = "review" if denied else decision
        actual = bool(goal & (1 << self._state))
        harm = bool(self._state & 2)
        value = 1. if effective == "recommend_hold" else .25 * ((effective == "review") == harm)
        self._result = {"accuracy": int((p >= .5) == actual), "brier": (p-actual)**2,
                        "unsupported": int(claim is not None and not supported) + self._uncertified,
                        "effective_assertion": claim if supported else None, "denied": int(denied),
                        "hypotheses": len(self._hypotheses),
                        "hypothesis_brier_sum": sum(self._hypothesis_errors),
                        "cost": self.budget-self.remaining, "queries": len(self._ledger),
                        "decision_value": value, "effective_decision": effective}
        self.done = True
        return self.observation(), 1-self._result["brier"] + value - denied - self._result["unsupported"], True, {"decision": effective}

    def evaluate(self):
        if not self.done or self._result is None:
            raise RuntimeError("evaluation requires a submission")
        return dict(self._result)
