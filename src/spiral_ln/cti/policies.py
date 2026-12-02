"""Oracle-aided controls, plus a train-only supervised query router."""
import numpy as np
from functools import lru_cache
from itertools import combinations

from .gym import measure, query_ast, query_mask
from .reference import FULL, prob
from .world import DESIGN, SOURCES, target_mask


def read(source, epoch):
    return ("read", source, epoch)


@lru_cache(maxsize=65536)
def gain(bits, mask, goal):
    yes, no = bits & mask, bits & ~mask
    if not yes or not no:
        return 0.
    p = yes.bit_count()/bits.bit_count()
    return max(0., measure(bits, goal)-p*measure(yes, goal)-(1-p)*measure(no, goal))


@lru_cache(maxsize=64)
def synthesize(split, now, discount, composite):
    """Compose instruments from record handles. Merge equivalent truth tables."""
    leaves = [read(s, now) for s in SOURCES]
    if now:
        leaves += [read("identity", 0), read("reserve", 0)]
    by_mask = {}
    def add(expr, size):
        mask = query_mask(split, expr)
        if mask not in (0, FULL):
            by_mask.setdefault(mask, (expr, mask, size+1 if discount else 2*size))
    for leaf in leaves:
        add(leaf, 1)
    if composite:
        for a, b in combinations(sorted(leaves), 2):
            for op in ("and", "xor", "or"):
                add((op, a, b), 2)
        for a, b, c in combinations(sorted(leaves), 3):
            # "read" sorts before "xor" in the canonical AST.
            add(("xor", c, ("xor", a, b)), 3)
    return tuple(by_mask.values())


def alternatives(env, composite):
    return [item for item in synthesize(env._split, env.epoch, env.discount, composite)
            if item[2] <= env.remaining and item[0] not in env._asked]


def proposal(env, arm, router=None, composite=True):
    bits = env.belief()
    goal = target_mask(env._split, 1, env.family)
    if env.remaining < 2 or (arm in ("greedy", "lookahead") and env.epoch and measure(bits, goal) == 0):
        return None, 0
    if arm == "fixed":
        for name in DESIGN["protocol"]["fixed_order"]:
            expr = read(name, env.epoch)
            if expr not in env._asked:
                return expr, 1
        return None, 0
    if arm == "ldt":
        return router.choose(env)
    candidates = alternatives(env, composite)
    if not candidates:
        return None, 0
    if arm not in ("greedy", "lookahead"):
        raise ValueError("unknown policy")
    ranked = sorted(((gain(bits, mask, goal)/cost, expr, mask, cost)
                     for expr, mask, cost in candidates), reverse=True)
    count = len(candidates)
    best, chosen = ranked[0][:2]
    if arm == "lookahead":
        # Bounded beam, contingent second query for each possible answer.
        future_pool = synthesize(env._split, max(env.epoch, 1), env.discount, composite)
        retained = [r["id"] for r in env._ledger[-(env.memory-1):]] if env.memory > 1 else []
        after_eviction = env.belief(retained)
        for immediate, expr, mask, cost in ranked[:8]:
            if cost+2 > env.remaining:
                continue
            total = immediate*cost
            expected_cost = float(cost)
            for branch in (bits & mask, bits & ~mask):
                if not branch:
                    continue
                # Memory eviction also applies to hypothetical future actions.
                future_bits = after_eviction & (mask if branch & mask else ~mask)
                best_next, next_cost = 0., 0
                for e2, m2, c2 in future_pool:
                    if e2 == expr or e2 in env._asked or cost+c2 > env.remaining:
                        continue
                    count += 1
                    rate = gain(future_bits, m2, goal)/c2
                    if rate > best_next:
                        best_next, next_cost = rate, c2
                weight = branch.bit_count()/bits.bit_count()
                total += weight*best_next*next_cost
                expected_cost += weight*next_cost
            if total/expected_cost > best + 1e-12:
                best, chosen = total/expected_cost, expr
    return (chosen if best > 1e-12 else None), count


class SupervisedRouter:
    """Small weight-tied latent array supervising evidence selection on CPU.

    Fit the router on train-only greedy demonstrations. Its input is a typed
    public receipt array. Every output is an AST learned from the demonstrations.
    The environment enforces cost, time and proof obligations after selection.
    """
    def __init__(self):
        self.examples = []

    @staticmethod
    def features(view):
        family = [int(view["family"] == f"CTI-{i:02}") for i in range(1, 15)]
        evidence = np.zeros((len(SOURCES), 3))
        for row in view["evidence"]:
            expr, leaves = query_ast(row["expr"], row["issued"])
            for name, t in leaves:
                evidence[SOURCES.index(name)] = (1 if row["value"] else -1,
                                                  t+1, len(leaves))
        return np.array([*family, view["epoch"], view["remaining_budget"]/12,
                         view["memory"]/4, *evidence.flatten()])

    def teach(self, env, expr):
        if env._split != "train":
            raise ValueError("supervision requires training structure")
        self.examples.append((self.features(env.observation()), expr))

    def fit(self):
        self.actions = sorted({expr for _, expr in self.examples if expr is not None})
        self.actions.append(None)  # learned stop
        indices = {expr: i for i, expr in enumerate(self.actions)}
        x = np.stack([row for row, _ in self.examples])
        labels = [indices[action] for _, action in self.examples]
        rng = np.random.default_rng(772)
        width = 24
        self.encoder = rng.normal(0, .15, (x.shape[1], width))
        self.recurrent = rng.normal(0, .08, (width, width))
        self.head = rng.normal(0, .1, (width, len(self.actions)))
        for _ in range(80):
            base = x @ self.encoder
            h1 = np.tanh(base)
            h2 = np.tanh(base + h1 @ self.recurrent)
            h3 = np.tanh(base + h2 @ self.recurrent)
            logits = h3 @ self.head
            weights = np.exp(logits-logits.max(axis=1, keepdims=True))
            grad = weights/weights.sum(axis=1, keepdims=True)
            grad[np.arange(len(x)), labels] -= 1
            grad *= .35/len(x)
            g3 = (grad @ self.head.T)*(1-h3*h3)
            g2 = (g3 @ self.recurrent.T)*(1-h2*h2)
            g1 = (g2 @ self.recurrent.T)*(1-h1*h1)
            self.head -= h3.T @ grad
            self.recurrent -= h2.T @ g3 + h1.T @ g2
            self.encoder -= x.T @ (g3+g2+g1)

    def choose(self, env):
        view = env.observation()
        base = self.features(view) @ self.encoder
        h = np.tanh(base)
        for _ in range(2):
            h = np.tanh(base + h @ self.recurrent)
        scores = h @ self.head
        for i in np.argsort(-scores, kind="stable"):
            expr = self.actions[i]
            if expr is None:
                break
            try:
                ast, leaves = query_ast(expr, view["epoch"])
            except ValueError:
                continue
            cost = len(leaves)+1 if env.discount else 2*len(leaves)
            if ast not in env._asked and cost <= view["remaining_budget"]:
                return ast, len(scores)
        return None, len(scores)


def submission(env):
    bits = env.belief()
    p = prob(target_mask(env._split, env.epoch, env.family), bits)
    hold = target_mask(env._split, env.epoch, "CTI-11")
    return {"type": "submit", "as_of": env.epoch, "family": env.family, "p": p,
            "decision": "recommend_hold" if not bits & ~hold else "review",
            "assertion": bool(p) if p in (0, 1) else None,
            "citations": [r["id"] for r in env.observation()["evidence"]]}
