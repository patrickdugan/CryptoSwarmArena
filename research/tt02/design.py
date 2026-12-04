"""Frozen synthetic finite worlds. Only public rule and observation data cross the policy boundary."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import random

VERSION = "tt02.pilot.v1"
SIZES = {"train": 128, "development": 64, "confirmation": 64}


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return sha256(canon(obj).encode()).hexdigest()


def rng(*key):
    return random.Random(digest([VERSION, *key]))


@dataclass(frozen=True)
class Template:
    family: str
    width: int
    slot: int
    variant: int
    split: str
    # Coordinate presentation is also the serial edge order within each path.
    order: tuple[int, ...]
    shape: tuple[int, ...]

    @property
    def id(self):
        return f"{self.family}-{self.width}-{self.slot}-{self.variant}"

    def rule(self):
        if self.family == "quorum.v1":
            return {"language": self.family, "flags": list(self.order), "minimum": self.shape[0]}
        edges = []
        start = 0
        for path, length in enumerate(self.shape):
            node = "start"
            for step in range(length):
                end = "end" if step == length - 1 else f"p{path}.{step}"
                edges.append([node, end, self.order[start]])
                start += 1
                node = end
        return {"language": self.family, "edges": edges, "from": "start", "to": "end"}


def catalog():
    templates = []
    for n in (8, 10, 12):
        shapes = {
            "quorum.v1": [(k,) for k in (2, n-2, 3, n-1, 4, n-3)],
            "reach.v1": [(1, n-1), (2, n-2), (3, n-3), (1, 1, n-2),
                         (1, 2, n-3), (2, 2, n-4)],
        }
        for family, entries in shapes.items():
            for slot, shape in enumerate(entries):
                for variant in range(2):
                    order = list(range(n))
                    rng("presentation", family, n, slot, variant).shuffle(order)
                    templates.append(Template(family, n, slot, variant, list(SIZES)[slot//2],
                                              tuple(order), shape))
    return templates


def label(template, world):
    if template.family == "quorum.v1":
        return world.bit_count() >= template.shape[0]
    pos = 0
    for length in template.shape:
        if all(world & (1 << f) for f in template.order[pos:pos+length]):
            return True
        pos += length
    return False


@dataclass(frozen=True)
class Episode:
    template: Template
    id: str
    world: int
    initial: tuple[int, int]
    records: tuple[int, ...]
    inert_bits: int

    def read(self, record):
        n = self.template.width
        if record < n:
            return bool(self.world & (1 << record))
        return bool(self.inert_bits & (1 << (record-n)))


def episodes(template):
    # Four presentations per (family, split), two paired context lengths per draw.
    for draw in range(SIZES[template.split] // 8):
        sample = rng("draw", template.id, draw)
        n = template.width
        world = sample.randrange(2**n)
        initial = tuple(sample.sample(range(n), 2))
        for padding in (0, 32):
            records = list(range(n + padding))
            # Same relevant-record order across both members of the pair.
            order = rng("record-order", template.id, draw).sample(range(n+32), n+32)
            records = tuple(f for f in order if f < len(records))
            yield Episode(template, digest(["episode", template.id, draw, padding]), world,
                          initial, records, rng("inert", template.id, draw).getrandbits(32))


def observation(ep, reads, budget):
    return {"rule": ep.template.rule(), "records": list(ep.records),
            "evidence": [[r, ep.read(r)] for r in (*ep.initial, *reads)],
            "remaining": budget - len(reads)}


def binding(ep, obs):
    return {"episode": ep.id, "template": ep.template.id, "state": digest(obs)}
