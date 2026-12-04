import json
from fractions import Fraction
from itertools import product
from pathlib import Path
import tempfile
import unittest

from spiral_ln.chs_cti_latent import (
    BUDGET, COST, EMPTY, FACTORS, POLICIES, SENSORS, STATES, Episode,
    cases, choose, evaluate, export_train, likelihood, optimal, posterior,
    risk, branches, observe, marginals, PENALTY,
)


class LatentCertificateTest(unittest.TestCase):
    def test_independent_exact_posterior(self):
        for regime in ("base", "shift"):
            for e in product((-1, 0, 1), repeat=len(SENSORS)):
                expected = []
                for s in STATES:
                    w = Fraction(1, 8)
                    for i, x in enumerate(e):
                        if x != -1:
                            p = Fraction(likelihood(regime, i, s), 1000)
                            w *= p if x else 1-p
                    expected.append(w)
                z = sum(expected)
                for a, b in zip(posterior(regime, e), expected):
                    self.assertAlmostEqual(a, float(b/z), places=14)

    def test_prior_and_ambiguous_evidence(self):
        self.assertEqual(posterior("base", EMPTY), (1/8,)*8)
        p = marginals(posterior("base", observe(EMPTY, 1, 1)))
        self.assertAlmostEqual(p[0], p[1])
        self.assertAlmostEqual(p[2], .5)
        self.assertTrue(0 < p[0] < 1)

    def test_budget_and_public_boundary(self):
        ep = Episode("base", (0,)*len(SENSORS))
        self.assertEqual(set(ep.public()), {"regime", "factors", "sensors", "costs",
                         "remaining", "evidence", "unknown", "states", "prior",
                         "positive_per_1000"})
        ep.query(2)
        with self.assertRaises(ValueError):
            ep.query(2)
        ep.query(3)
        with self.assertRaises(ValueError):
            ep.query(0)
        self.assertEqual(ep.remaining, 0)

    def test_dp_dominates_fixed_and_greedy_in_expectation(self):
        def expected(policy, regime, e, budget):
            i = choose(policy, regime, e, budget)
            if i == -1:
                return risk(posterior(regime, e))
            return PENALTY*COST[i]+sum(p*expected(policy, regime, nxt, budget-COST[i])
                                       for p, nxt in branches(regime, e, i))
        for r in ("base", "shift"):
            v = optimal(r, EMPTY, BUDGET)[0]
            for policy in POLICIES:
                self.assertLessEqual(v, expected(policy, r, EMPTY, BUDGET)+1e-12)
            self.assertAlmostEqual(v, expected("optimal", r, EMPTY, BUDGET))

    def test_split_and_export(self):
        self.assertEqual(len(list(cases("train", 16))), 16)
        self.assertNotEqual(list(cases("train", 16)), list(cases("dev", 16)))
        self.assertEqual({r for r, _, _ in cases("confirm", 16)}, {"shift"})
        self.assertEqual(evaluate("dev", 16), evaluate("dev", 16))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"train.jsonl"
            export_train(path, 16)
            rows = [json.loads(x) for x in path.read_text().splitlines()]
            self.assertEqual(len(rows), 16)
            for row in rows:
                self.assertEqual(set(row), {"schema", "steps"})
                self.assertEqual(row["steps"][-1]["teacher"]["action"], "stop")
                for step in row["steps"]:
                    obs, teacher = step["observation"], step["teacher"]
                    self.assertAlmostEqual(sum(teacher["posterior"]), 1)
                    self.assertNotIn("signals", obs)
                    self.assertNotIn("truth", obs)
                    self.assertNotIn("seed", obs)


if __name__ == "__main__":
    unittest.main()
