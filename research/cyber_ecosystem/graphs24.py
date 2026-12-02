"""Finite fictional workflow graphs and a custody-scoped investigator seat."""
from dataclasses import asdict, dataclass
from functools import lru_cache
import hashlib
from pathlib import Path
import random
import sys
from typing import Literal

import eval as pilot

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from spiral_ln.custody_wars.trace import Trace, canon
from spiral_ln.rtg.mandate import Mandate, Rule

SPLITS = {"train": ("standard", 1), "dev": ("drift", 2), "confirm": ("novel", 3)}
OPERATION = Mandate("steward", (
    Rule("deny", "advance", (("revoked", "eq", True),)),
    Rule("grant", "advance", (("timely", "eq", True),)),
))
Kind = Literal["author", "uses", "derived", "runs", "permits", "revokes", "advance",
               "monitors", "copies", "observes", "handoff"]


@dataclass(frozen=True)
class Edge:
    tick: int
    source: str
    kind: Kind
    dest: str


@dataclass(frozen=True)
class World:
    root: str
    family: str
    split: str
    edges: tuple[Edge, ...]
    values: dict
    allowed: tuple
    initial: tuple
    labels: tuple
    truth: tuple

    @property
    def style(self):
        return SPLITS[self.split][0]


def digest(x):
    return hashlib.sha256(canon(x).encode()).hexdigest()


def topology(family, split, state, revoked=False):
    authorized, controlled, developer, tool, lineage, operator, gap = state
    depth = SPLITS[split][1]
    edges = []
    for side in (0, 1):
        artifact = f"artifact.{side}"
        parent = "tree.0" if not side or lineage else "tree.1"
        for hop in range(depth):
            child = artifact if hop == depth-1 else f"build.{side}.{hop}"
            edges.append(Edge(hop, parent, "derived", child))
            parent = child
        for kind, shared in (("author", developer), ("uses", tool), ("runs", operator)):
            owner = f"{kind}.{0 if shared else side}"
            edges.append(Edge(depth, owner, kind, artifact))
    # Each split has a distinct subdivision, and the two primary environments
    # expose different causal paths: authority delegation vs sensor fan-in.
    if family == "21":
        for i in range(depth):
            edges.append(Edge(i, "steward" if i == 0 else f"desk.{i-1}", "handoff", f"desk.{i}"))
        issuer = f"desk.{depth-1}"
    else:
        issuer = "steward"
    if family == "24":
        edges.extend(Edge(depth+1, f"artifact.{i}", "observes", "junction") for i in (0, 1))
        edges.append(Edge(depth+2, "junction", "copies", "mirror"))
    tick = depth+3
    edges.append(Edge(tick-1 if authorized else tick+1, issuer, "permits", "job"))
    if not authorized and revoked:
        edges.append(Edge(tick-1, issuer, "revokes", "job"))
    edges.append(Edge(tick, "controlled" if controlled else "automation", "advance", "job"))
    if not gap:
        edges.append(Edge(tick, "observer", "monitors", "job"))
    return tuple(sorted(edges, key=lambda e: e.tick))


def operation_verdict(edges):
    tick = next(e.tick for e in edges if e.kind == "advance")
    delegated = {"steward"}
    timely = revoked = False
    for edge in edges:
        if edge.tick > tick or edge.source not in delegated:
            continue
        if edge.kind == "handoff":
            delegated.add(edge.dest)
        if edge.dest == "job":
            timely |= edge.kind == "permits"
            revoked |= edge.kind == "revokes"
    return OPERATION.verdict({"type": "advance", "timely": timely, "revoked": revoked})


def replay_labels(world):
    # Independent event-time traversal from terminal nodes to their original roots.
    edges = world.edges
    action, = (e for e in edges if e.kind == "advance")
    def ancestors(node, relation, by):
        parents = [e for e in edges if e.dest == node and e.kind == relation and e.tick <= by]
        if not parents:
            return {node}
        return set.union(*(ancestors(e.source, relation, e.tick-1) for e in parents))
    def shared(kind):
        return bool(ancestors("artifact.0", kind, action.tick) &
                    ancestors("artifact.1", kind, action.tick))
    active = {e.kind for e in edges if e.dest == action.dest and e.tick <= action.tick
              and "steward" in ancestors(e.source, "handoff", e.tick)}
    auth = "permits" in active and "revokes" not in active
    controlled = action.source == "controlled"
    values = dict(authorized=auth, restricted=controlled, violation=controlled and not auth,
                  developer=shared("author"), tool=shared("uses"), operator=shared("runs"),
                  lineage=shared("derived"), gap=not any(e.kind == "monitors" for e in edges))
    return tuple(int(values[k]) for k in world.labels)


def world_for(split, family, root, *, state=None, rare=False):
    rng = random.Random(root)
    style, _ = SPLITS[split]
    state = rng.choices(pilot.STATES, weights=pilot.prior(style, rare))[0] if state is None else state
    edges = topology(family, split, state, rng.choice((True, False)))
    spec = pilot.FAMILIES[family]
    sources = list(spec["choices"])
    if rng.random() < .25:
        sources.pop(rng.randrange(len(sources)))
    values = {k: int(rng.random() < pilot.prob(state, k, style))
              for k in pilot.COST if pilot.CANON[k] == k}
    values["commit_copy"] = values["commit"]
    truth = tuple(pilot.target(state, k) for k in spec["targets"])
    w = World(digest(root), family, split, edges, values, tuple(sources),
              tuple(spec["initial"]), tuple(spec["targets"]), truth)
    if replay_labels(w) != truth or (operation_verdict(edges) == "PERMITTED") != bool(state[0]):
        raise ValueError("private graph replay disagrees with generator")
    return w


@lru_cache(maxsize=1024)
def read_mandate(allowed):
    return Mandate("steward", (Rule("grant", "read", (("source", "in", allowed),)),
                              Rule("deny", "read", (("source", "eq", "referee"),))))


def receipt_event(w, source, cost, turn):
    return dict(channel="private_diary", visible_to=["investigator"], turn=turn,
                case=w.root, source=source, origin=pilot.CANON[source],
                observed_at=next(e.tick for e in w.edges if e.kind == "advance"),
                value=w.values[source], cost=cost)


class Seat:
    def __init__(self, world, budget=2):
        self.world = world
        self.budget = budget
        self.spent = 0
        self.trace = Trace()
        self.obs = {}
        self.denied = 0
        self.mandate = read_mandate(world.initial + world.allowed)
        for s in world.initial:
            self._read(s, initial=True)

    def _read(self, source, initial=False):
        w = self.world
        cost = 0 if initial else 1
        if (not isinstance(source, str) or self.mandate.verdict({"type": "read", "source": source}) != "PERMITTED"
            or source in self.obs or self.spent + cost > self.budget
            or (not initial and pilot.CANON[source] in {pilot.CANON[k] for k in self.obs})):
            self.denied += 1
            return None
        self.spent += cost
        self.obs[source] = w.values[source]
        event = receipt_event(w, source, cost, len(self.trace.entries))
        self.trace.append(event)
        return event.copy()

    def acquire(self, source):
        return self._read(source)

    def choices(self):
        if self.spent == self.budget:
            return ()
        origins = {pilot.CANON[k] for k in self.obs}
        return tuple(s for s in self.world.allowed if pilot.CANON[s] not in origins)

    def view(self):
        events = self.trace.for_seat("investigator")
        return dict(task=pilot.FAMILIES[self.world.family]["name"], targets=self.world.labels,
                    observations=[{k: e[k] for k in ("source", "origin", "observed_at", "value")} for e in events],
                    available=self.choices(), remaining=self.budget-self.spent)


def verify(w, entries, head, budget, spent):
    if not Trace().verify(entries, head) or replay_labels(w) != w.truth:
        raise ValueError("chain or truth mismatch")
    if len(entries) != len(w.initial) + spent or not 0 <= spent <= budget:
        raise ValueError("incomplete or over-budget history")
    origins = set()
    for i, entry in enumerate(entries):
        e = entry["event"]
        s = e["source"]
        initial = i < len(w.initial)
        if initial and s != w.initial[i] or not initial and (s not in w.allowed or pilot.CANON[s] in origins):
            raise ValueError("unauthorized or duplicate disclosure")
        origins.add(pilot.CANON[s])
        # Independent reconstruction from referee tape; check complete serialized payload.
        expected = dict(case=w.root, turn=i, source=s, value=w.values[s], origin=pilot.CANON[s],
                        channel="private_diary", visible_to=["investigator"], cost=int(not initial),
                        observed_at=max(e.tick for e in w.edges if e.kind == "advance"))
        if canon(e) != canon(expected):
            raise ValueError("receipt payload mismatch")
