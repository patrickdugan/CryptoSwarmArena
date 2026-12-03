import json
from pathlib import Path
import tempfile
import unittest

from spiral_ln.chs_cti_latent import COST, SENSORS, STATES
from spiral_ln.chs_cti_varied import clear_caches, evaluate, export_train, table_id, world


class VariedCalibrationTest(unittest.TestCase):
    def tearDown(self):
        clear_caches()

    def test_disjoint_likelihood_tables(self):
        ids = set()
        for split in ("train", "dev", "confirm"):
            for i in range(32):
                table, budget, state, signals = world(split, i)
                self.assertEqual(world(split, i), (table, budget, state, signals))
                self.assertIn(state, STATES)
                self.assertTrue(1 <= budget <= sum(COST))
                self.assertTrue(all(25 <= p <= 975 for row in table for p in row))
                ident = table_id(table)
                self.assertNotIn(ident, ids)
                ids.add(ident)

    def test_export_and_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"train.jsonl"
            stats = export_train(path, 32)
            self.assertEqual(stats["distinct_tables"], 32)
            self.assertEqual(stats["unique_observations"], stats["decision_rows"])
            self.assertGreater(len(stats["actions"]), 3)
            for line in path.read_text().splitlines():
                row = json.loads(line)
                self.assertEqual(row["schema"], "chs-cti-posterior-v2")
                steps = row["steps"]
                self.assertEqual(steps[-1]["teacher"]["action"], "stop")
                for a, b in zip(steps, steps[1:]):
                    i = SENSORS.index(a["teacher"]["action"])
                    self.assertEqual(a["observation"]["evidence"][i], -1)
                    self.assertIn(b["observation"]["evidence"][i], (0, 1))
                    self.assertEqual(a["observation"]["remaining"]-COST[i],
                                     b["observation"]["remaining"])
        for split in ("dev", "confirm"):
            row = evaluate(split, 16)
            self.assertEqual(row["distinct_tables"], 16)
            self.assertLessEqual(row["policies"]["optimal"]["objective"],
                                 row["policies"]["fixed"]["objective"]+1e-12)


if __name__ == "__main__":
    unittest.main()
