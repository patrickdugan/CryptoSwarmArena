import itertools
import json
import unittest

import audit_splits as audit


def truth_table(width, predicate):
    """Construct a witness from its tuple of Boolean inputs."""
    return sum(
        int(predicate(tuple(bool(world & (1 << j)) for j in range(width)))) << world
        for world in range(1 << width)
    )


class SplitAudit(unittest.TestCase):
    def test_swapping_coordinates_matches_independent_predicate(self):
        left = truth_table(3, lambda bits: bits[0] and not bits[1] or bits[2])
        expected = truth_table(3, lambda bits: bits[2] and not bits[0] or bits[1])
        self.assertEqual(audit.permute_truth_table(left, (2, 0, 1)), expected)

    def test_every_small_table_is_invariant_under_each_coordinate_renaming(self):
        for mask in range(1 << (1 << 3)):
            canonical = audit.canonical_truth_table(mask, 3)
            for permutation in itertools.permutations(range(3)):
                renamed = audit.permute_truth_table(mask, permutation)
                self.assertEqual(audit.canonical_truth_table(renamed, 3), canonical)
                self.assertEqual(renamed.bit_count(), mask.bit_count())

    def test_canonicalizer_keeps_and_or_distinct(self):
        conjunction = truth_table(3, all)
        disjunction = truth_table(3, any)
        self.assertNotEqual(audit.canonical_truth_table(conjunction, 3),
                            audit.canonical_truth_table(disjunction, 3))

    def test_bounded_inputs_reject_invalid_tables_and_coordinates(self):
        for mask, width in ((-1, 3), (256, 3), (True, 3), (0, 0), (0, 7)):
            with self.assertRaises(ValueError):
                audit.canonical_truth_table(mask, width)
        for permutation in ((0, 0), (True, 0), [0, 1], (0, 2)):
            with self.assertRaises(ValueError):
                audit.permute_truth_table(0, permutation)

    def test_report_is_deterministic_json_and_accounts_for_repetitions(self):
        report = audit.audit()
        self.assertEqual(json.loads(json.dumps(report)), report)
        self.assertEqual(report, audit.audit())
        self.assertEqual(sum(split["episodes"] for split in report["splits"].values()), 69632)
        for split in report["splits"].values():
            self.assertEqual(split["episodes"],
                             split["unique_initial_observations"] + split["repeated_initial_observations"])
            self.assertLessEqual(split["unique_initial_observations"],
                                 split["unique_template_world_observation_masks"])
            self.assertLessEqual(split["unique_template_world_observation_masks"], split["episodes"])
        pair = report["split_pairs"]["train_confirm"]
        self.assertEqual(pair["exact_truth_table_overlap"], 0)
        self.assertGreater(pair["right_template_matches_under_renaming"], 0)
        self.assertEqual(pair["right_template_matches_under_renaming"],
                         len(pair["right_templates_matching_left_under_renaming"]))


if __name__ == "__main__":
    unittest.main()
