"""Audit repetitions and semantic overlap in the frozen six-fact TT-01 pilot.

Coordinate permutations rename facts. They preserve their values and the output
label, so this audit neither flips facts nor identifies complementary decisions.
The frozen split allocation is left intact; this report describes its limits.
"""
from __future__ import annotations

import argparse
from collections import Counter
from functools import lru_cache
from itertools import combinations, permutations
import json
from pathlib import Path

if __package__:
    from . import tt01 as t
else:
    import tt01 as t


def _validate_width(width: int) -> None:
    if type(width) is not int or not 1 <= width <= 6:
        raise ValueError("coordinate audit supports one to six facts")


def _validate_table(mask: int, width: int) -> None:
    _validate_width(width)
    if type(mask) is not int or not 0 <= mask < (1 << (1 << width)):
        raise ValueError("truth table must contain exactly the bounded world bits")


def _world_map(permutation: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(
        sum(((world >> old) & 1) << new for old, new in enumerate(permutation))
        for world in range(1 << len(permutation))
    )


def _apply_map(mask: int, mapping: tuple[int, ...]) -> int:
    return sum(((mask >> old) & 1) << new for old, new in enumerate(mapping))


def permute_truth_table(mask: int, permutation: tuple[int, ...]) -> int:
    """Move old fact ``i`` to ``permutation[i]``, preserving every label."""
    if type(permutation) is not tuple:
        raise ValueError("permutation must be a tuple of fact indices")
    _validate_table(mask, len(permutation))
    if (any(type(index) is not int for index in permutation)
            or set(permutation) != set(range(len(permutation)))):
        raise ValueError("permutation must contain each fact index once")
    return _apply_map(mask, _world_map(permutation))


@lru_cache(maxsize=6)
def _all_world_maps(width: int) -> tuple[tuple[int, ...], ...]:
    _validate_width(width)
    return tuple(_world_map(p) for p in permutations(range(width)))


@lru_cache(maxsize=512)
def canonical_truth_table(mask: int, width: int = t.N) -> int:
    """Return the smallest truth-table bitmask under coordinate permutations."""
    _validate_table(mask, width)
    return min(_apply_map(mask, mapping) for mapping in _all_world_maps(width))


def _overlap(left: list[tuple[int, int]], right: list[tuple[int, int]],
             truth: dict[tuple[int, int], int],
             canonical: dict[tuple[int, int], int]) -> dict:
    left_exact = {truth[key] for key in left}
    left_classes = {canonical[key] for key in left}
    right_classes = {canonical[key] for key in right}
    matching = [key for key in right if canonical[key] in left_classes]
    return {
        "exact_truth_table_overlap": len(left_exact & {truth[key] for key in right}),
        "coordinate_class_overlap": len(left_classes & right_classes),
        "right_template_count": len(right),
        "right_templates_matching_left_under_renaming": [
            f"TT{family:02d}-V{variant}" for family, variant in matching
        ],
        "right_template_matches_under_renaming": len(matching),
    }


def audit() -> dict:
    """Return a timestamp-free report without changing any benchmark state."""
    templates = [(family, variant) for family in t.FAMILIES for variant in range(8)]
    truth = {key: t.label_mask(*key) for key in templates}
    canonical = {key: canonical_truth_table(mask) for key, mask in truth.items()}
    split_keys = {
        split: [key for key in templates if key[1] in variants]
        for split, (_, variants) in t.SPLITS.items()
    }
    pairs = list(combinations(t.SPLITS, 2))
    split_counts = {}
    for split in t.SPLITS:
        states: set[tuple[int, ...]] = set()
        observations: Counter = Counter()
        episode_count = 0
        for family in t.FAMILIES:
            for episode in t.split_episodes(family, split):
                episode_count += 1
                states.add((family, episode["variant"], episode["world"], episode["known_mask"]))
                observations[(family, episode["variant"], episode["known_mask"],
                              episode["known_values"])] += 1
        split_counts[split] = {
            "episodes": episode_count,
            "unique_template_world_observation_masks": len(states),
            "unique_initial_observations": len(observations),
            "repeated_initial_observations": episode_count - len(observations),
            "maximum_initial_observation_multiplicity": max(observations.values()),
        }
    return {
        "schema": "tt01.split_audit.v1",
        "scope": "frozen finite-world pilot",
        "seed": t.SEED,
        "facts": t.N,
        "worlds_per_template": t.WORLDS,
        "coordinate_permutations_checked": len(_all_world_maps(t.N)),
        "equivalence_definition": "fact-coordinate permutations only; fact values and output labels preserved",
        "observation_identity": ["family", "variant", "known_mask", "known_values"],
        "templates": len(templates),
        "unique_exact_truth_tables": len(set(truth.values())),
        "unique_coordinate_permutation_classes": len(set(canonical.values())),
        "splits": split_counts,
        "split_pairs": {
            f"{left}_{right}": _overlap(split_keys[left], split_keys[right], truth, canonical)
            for left, right in pairs
        },
        "per_family": {
            str(family): {
                "name": t.FAMILIES[family][0],
                "split_pairs": {
                    f"{left}_{right}": _overlap(
                        [key for key in split_keys[left] if key[0] == family],
                        [key for key in split_keys[right] if key[0] == family],
                        truth, canonical,
                    ) for left, right in pairs
                },
            } for family in t.FAMILIES
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="optional JSON report path")
    args = parser.parse_args()
    report = audit()
    encoded = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(encoded, encoding="utf-8")
    print(encoded, end="")


if __name__ == "__main__":
    main()
