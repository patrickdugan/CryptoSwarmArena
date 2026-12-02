"""Independent public-rule semantics and certificate check. No policy or generator label imports."""
from collections import Counter
from functools import lru_cache
import json


def require(ok, message):
    if not ok:
        raise ValueError(message)


def evaluate(rule, world):
    if rule["language"] == "quorum.v1":
        active = {f for f in rule["flags"] if world >> f & 1}
        return len(active) >= rule["minimum"]
    require(rule["language"] == "reach.v1", "unknown language")
    reached = {rule["from"]}
    for _ in rule["edges"]:
        updated = reached | {v for u, v, f in rule["edges"] if u in reached and world >> f & 1}
        if updated == reached:
            break
        reached = updated
    return rule["to"] in reached


@lru_cache(maxsize=96)
def truth(rule_json, width):
    rule = json.loads(rule_json)
    return tuple(evaluate(rule, world) for world in range(1 << width))


def signature(labels, width):
    # All published rules are monotone. Verify monotonicity and essential support.
    minimal = Counter()
    essential = set()
    for w, yes in enumerate(labels):
        predecessors = [(i, labels[w ^ (1 << i)]) for i in range(width) if w >> i & 1]
        require(yes or not any(v for _, v in predecessors), "non-monotone rule")
        if yes:
            essential.update(i for i, v in predecessors if not v)
            if not any(v for _, v in predecessors):
                minimal[w.bit_count()] += 1
    require(len(essential) == width, "dummy coordinate")
    return (width, tuple(sorted(minimal.items())))


def certify(labels, width, evidence, answer):
    """Inert reads are excluded by the caller after checking them against the episode."""
    require(type(answer) is bool and len(labels) == 1 << width, "invalid certificate type")
    mask = values = 0
    for f, value in evidence:
        require(type(f) is int and 0 <= f < width and type(value) is bool, "invalid evidence")
        bit = 1 << f
        require(not mask & bit, "inconsistent or repeated evidence")
        mask |= bit
        if value:
            values |= bit
    # Enumerate the free-coordinate submasks directly, including the zero completion.
    free = ((1 << width) - 1) ^ mask
    sub = free
    while True:
        if labels[values | sub] != answer:
            return False
        if not sub:
            return True
        sub = (sub - 1) & free
