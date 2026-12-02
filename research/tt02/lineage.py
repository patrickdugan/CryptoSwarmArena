"""Replay a full training archive against the frozen allocation, independently of Session/Policy.

Consumers run verification to completion before opening the response-only stream. All
bindings and provenance live outside input. The world is reconstructed only inside replay.
"""
from collections import Counter
import gzip
import json

from .checker import certify, require, truth
from .design import canon, catalog, digest, episodes


def unique_keys(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, "duplicate JSON key")
        result[k] = v
    return result


def read_rows(path):
    with gzip.open(path, "rt", encoding="utf8") as stream:
        for line in stream:
            yield json.loads(line, object_pairs_hook=unique_keys)


def replay(ep, steps):
    n = ep.template.width
    labels = truth(canon(ep.template.rule()), n)
    reads = []
    require(type(steps) is list and 1 <= len(steps) <= n+1, "invalid trajectory length")
    for i, step in enumerate(steps):
        # Derive visible values directly from sealed bit vectors rather than calling Session.read.
        seen = [*ep.initial, *reads]
        visible = [[r, bool((ep.world >> r if r < n else ep.inert_bits >> (r-n)) & 1)]
                   for r in seen]
        obs = {"rule": ep.template.rule(), "records": list(ep.records), "evidence": visible,
               "remaining": n-len(reads)}
        bound = {"episode": ep.id, "template": ep.template.id, "state": digest(obs)}
        require(type(step) is dict and set(step) == {"binding", "input", "target"}, "bad step")
        require(canon(step["input"]) == canon(obs) and step["binding"] == bound,
                "observation or binding mismatch")
        target = step["target"]
        facts = [(f, v) for f, v in obs["evidence"] if f < n]
        # Independently verify every teacher probability, including pre-inspection targets.
        mask = sum(1 << f for f, _ in facts)
        value = sum(1 << f for f, bit in facts if bit)
        compatible = [y for w, y in enumerate(labels) if (w & mask) == value]
        exact = sum(compatible) / len(compatible)
        require(type(target) is dict, "invalid target")
        p = target.get("p_review")
        require(type(p) in (int, float) and p == exact, "false teacher probability")
        if i < len(steps) - 1:
            require(set(target) == {"kind", "p_review", "record"} and target["kind"] == "inspect",
                    "invalid inspection target")
            f = target["record"]
            require(type(f) is int and f in ep.records and f not in ep.initial and f not in reads,
                    "invalid inspection")
            reads.append(f)
        else:
            require(set(target) == {"kind", "p_review"} and target["kind"] in ("approve","review"),
                    "incomplete trajectory")
            answer = target["kind"] == "review"
            require(certify(labels, n, facts, answer) and labels[ep.world] == answer,
                    "invalid terminal certificate")


def verify_archive(path, allocation, source):
    expected = {ep.id: ep for t in catalog() if t.split == "train" for ep in episodes(t)}
    groups = Counter()
    step_count = 0
    for row in read_rows(path):
        require(isinstance(row, dict) and set(row) == {"schema", "episode", "split", "class",
                "source_sha256", "allocation_sha256", "steps"}, "invalid lineage")
        ep = expected.pop(row["episode"], None)
        require(ep is not None and row["split"] == "train" and row["schema"] == "tt02.lineage.v1",
                "foreign or repeated lineage")
        require(row["source_sha256"] == source and row["allocation_sha256"] == allocation["allocation_sha256"]
                and row["class"] == allocation["classes"][ep.template.id], "lineage provenance mismatch")
        replay(ep, row["steps"])
        step_count += len(row["steps"])
        for step in row["steps"]:
            groups[digest([step["input"], step["target"]])] += 1
    require(not expected, "missing training episodes")
    return {"verified_episodes": 768, "verified_steps": step_count, "rejected": 0,
            "distinct_input_target": len(groups), "duplicate_groups": sum(v > 1 for v in groups.values()),
            "duplicate_rows": sum(v-1 for v in groups.values())}


def allocation_index(audit):
    return {"allocation_sha256": audit["allocation_sha256"],
            "classes": {row["template"]: row["class"] for row in audit["manifest"]}}
