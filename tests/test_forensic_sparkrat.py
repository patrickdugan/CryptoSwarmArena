"""Contract tests for SPARK-ATTR-01."""
from dataclasses import replace
import unittest

from spiral_ln.forensic_casebook import run_investigation
from spiral_ln.forensic_sparkrat import evaluate, fixtures


class SparkAttributionTests(unittest.TestCase):
    def test_contract(self):
        result = evaluate()
        self.assertEqual(result["cases"], 12)
        self.assertEqual(result["contract_passes"], 12)
        self.assertEqual(result["totals"]["reviewed"], {"tp": 3, "fp": 0, "fn": 3})
        self.assertGreater(result["totals"]["naive"]["fp"], 0)

    def test_deterministic(self):
        self.assertEqual(evaluate(), evaluate())

    def test_order_invariance(self):
        for case, _ in fixtures():
            reversed_case = replace(case, observations=tuple(reversed(case.observations)))
            self.assertEqual(run_investigation(case), run_investigation(reversed_case))

    def test_refutation_and_conflict(self):
        conflict = run_investigation(fixtures()[6][0])["findings"][0]
        refuted = run_investigation(fixtures()[7][0])["findings"][0]
        self.assertEqual(conflict["decision"], "unresolved")
        self.assertEqual(refuted["decision"], "contradicted")

    def test_provenance_and_revocation(self):
        copied = run_investigation(fixtures()[4][0])["findings"][0]
        self.assertEqual(copied["independent_origins"], 1)
        revoked = run_investigation(fixtures()[8][0])
        self.assertEqual(revoked["findings"][0]["decision"], "unresolved")
        self.assertTrue(any(x.get("reason") == "revoked" for x in revoked["audit"]))

    def test_oracle_separation(self):
        for case, oracle in fixtures():
            self.assertFalse(hasattr(case, "truth"))
            self.assertNotIn("truth", run_investigation(case))
            self.assertEqual(case.case_id, oracle.case_id)
