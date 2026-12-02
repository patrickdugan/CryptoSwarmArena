"""Evaluator-owned offline session. Policy callable receives only a detached JSON observation."""
import math

from .checker import certify, require, truth
from .design import binding, canon, observation

TERMINALS = {"approve", "review", "abstain"}


class Session:
    def __init__(self, episode, budget):
        require(type(budget) is int and 0 <= budget <= episode.template.width, "invalid budget")
        self._episode = episode
        self._budget = budget
        self._reads = []
        self._ended = False

    def request(self):
        require(not self._ended, "episode closed")
        obs = observation(self._episode, self._reads, self._budget)
        return {"binding": binding(self._episode, obs), "input": obs}

    def submit(self, bound_action):
        request = self.request()
        require(type(bound_action) is dict and set(bound_action) == {"binding", "action"},
                "invalid envelope")
        require(bound_action["binding"] == request["binding"], "stale or foreign binding")
        action = bound_action["action"]
        require(type(action) is dict, "invalid action")
        kind = action.get("kind")
        fields = {"kind", "p_review", "record"} if kind == "inspect" else {"kind", "p_review"}
        require(set(action) == fields, "unexpected action fields")
        p = action["p_review"]
        require(type(p) in (float, int) and 0 <= p <= 1 and math.isfinite(p), "invalid probability")
        ep = self._episode
        obs = request["input"]
        if kind == "inspect":
            record = action["record"]
            require(type(record) is int and record in ep.records, "unknown record")
            require(record not in ep.initial and record not in self._reads, "duplicate inspection")
            require(obs["remaining"] > 0, "budget exhausted")
            self._reads.append(record)
            return
        require(kind in TERMINALS, "unknown terminal")
        if kind != "abstain":
            n = ep.template.width
            labels = truth(canon(obs["rule"]), n)
            facts = [(f, v) for f, v in obs["evidence"] if f < n]
            require(certify(labels, n, facts, kind == "review"), "missing or contrary evidence")
        self._ended = True
