from collections import Counter, defaultdict
from itertools import combinations

from .checker import require, signature, truth
from .design import SIZES, canon, catalog, digest, episodes, label


def concentration(counts):
    size = sum(counts.values())
    return {"unique": len(counts), "repetitions": size - len(counts),
            "duplicate_groups": sum(v > 1 for v in counts.values()), "max": max(counts.values()),
            "kish": size**2 / sum(v*v for v in counts.values())}


def audit():
    templates = catalog()
    classes = defaultdict(list)
    by_split = {s: defaultdict(Counter) for s in SIZES}
    manifest = []
    checked = 0
    seen_ids = set()
    canonical_tables = {}
    for t in templates:
        labels = truth(canon(t.rule()), t.width)
        require(all(v == label(t, w) for w, v in enumerate(labels)), "ground truth disagreement")
        checked += len(labels)
        sig = signature(labels, t.width)
        cid = digest(sig)
        classes[cid].append(t)
        # Explicit permutation witness mapping position j to t.order[j].
        normalized = bytes(labels[sum(((w >> j) & 1) << f for j, f in enumerate(t.order))]
                           for w in range(len(labels)))
        require(canonical_tables.setdefault(cid, normalized) == normalized, "invalid equivalence")
        manifest.append({"template": t.id, "class": cid, "signature": sig, "order": t.order,
                         "rule_sha256": digest(t.rule()), "split": t.split})
        counters = by_split[t.split]
        for ep in episodes(t):
            require(ep.id not in seen_ids, "duplicate episode ID")
            seen_ids.add(ep.id)
            evidence = tuple(sorted((f, ep.read(f)) for f in ep.initial))
            counters["structure"][cid] += 1
            counters["template_world"][t.id, ep.world] += 1
            counters["initial_evidence"][t.id, evidence] += 1
            counters["initial_by_padding"][t.id, evidence, len(ep.records)] += 1
            counters["model_visible_initial"][t.id, tuple(ep.records), ep.initial,
                                              tuple(ep.read(f) for f in ep.initial)] += 1
    require(len(classes) == 36 and all(len(ts) == 2 and len({t.split for t in ts}) == 1
                                      for ts in classes.values()), "structural allocation drift")
    intersections = {f"{a}/{b}": sorted(by_split[a]["structure"].keys() &
                                          by_split[b]["structure"].keys())
                     for a, b in combinations(SIZES, 2)}
    counts = {s: {k: concentration(v) for k, v in groups.items()} for s, groups in by_split.items()}
    return {"manifest": manifest, "allocation_sha256": digest(manifest), "splits": counts,
            "class_intersections": intersections, "exhaustive_label_checks": checked}
