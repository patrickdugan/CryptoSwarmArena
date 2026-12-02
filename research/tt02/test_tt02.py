import copy
import unittest

from .audit import audit
from .checker import certify
from .design import canon, catalog, digest, episodes, label
from .environment import Session
from .lineage import replay, unique_keys
from .policies import ARMS, Policy, compile_rule
from .qualify import run_episode


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.ep = next(episodes(catalog()[0]))
        self.env = Session(self.ep, 1)

    def submit(self, action, bound=None):
        self.env.submit({"binding": bound or self.env.request()["binding"], "action": action})

    def test_context_and_budget(self):
        request = self.env.request()
        expected = copy.deepcopy(request)
        request["input"]["records"].clear()
        self.assertEqual(self.env.request(), expected)
        read = next(r for r in self.ep.records if r not in self.ep.initial)
        inspect = {"kind": "inspect", "record": read, "p_review": 0.5}
        for k in ("template", "episode", "state"):
            with self.subTest(k=k), self.assertRaises(ValueError):
                self.submit(inspect, {**expected["binding"], k: "changed"})
        for bad in (True, self.ep.initial[0], -1, 999):
            with self.subTest(record=bad), self.assertRaises(ValueError):
                self.submit({**inspect, "record": bad})
        self.submit(inspect)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.submit(inspect, expected["binding"])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.submit(inspect)
        other = next(r for r in self.ep.records if r not in (*self.ep.initial, read))
        with self.assertRaisesRegex(ValueError, "exhausted"):
            self.submit({**inspect, "record": other})
        self.submit({"kind": "abstain", "p_review": 0.5})
        with self.assertRaisesRegex(ValueError, "closed"):
            self.env.request()

    def test_uncertainty_and_incomplete_certificate(self):
        ep = next(episodes(catalog()[8]))  # threshold 4 in eight dimensions
        self.env = Session(ep, 0)
        for p in (float("nan"), True, -1, "0", 1.1):
            with self.assertRaises(ValueError):
                self.submit({"kind": "abstain", "p_review": p})
        for k in ("approve", "review"):
            with self.assertRaisesRegex(ValueError, "evidence"):
                self.submit({"kind": k, "p_review": 0.5})
        with self.assertRaises(ValueError):
            certify([False, True], 1, [(0, True), (0, False)], True)

    def test_replay_rejects_rehashed_future_or_forged_values(self):
        steps = run_episode(self.ep, "full")
        replay(self.ep, steps)
        for field in ("future", "value", "type", "probability", "binding", "terminal"):
            forged = copy.deepcopy(steps)
            step = forged[0]
            if field == "future":
                step["input"]["future"] = forged[-1]
            elif field == "value":
                step["input"]["evidence"][0][1] ^= True
            elif field == "type":
                step["input"]["evidence"][0][1] = int(step["input"]["evidence"][0][1])
            elif field == "probability":
                step["target"]["p_review"] = -1
            elif field == "binding":
                step["binding"]["episode"] = "foreign"
            else:
                forged[-1]["target"]["kind"] = "abstain"
            step["binding"]["state"] = digest(step["input"])
            with self.subTest(field=field), self.assertRaises(ValueError):
                replay(self.ep, forged)
        with self.assertRaises(ValueError):
            unique_keys([("target", 1), ("target", 0)])

    def test_held_out_allocation_and_policy_labels(self):
        a = audit()
        self.assertEqual(a["allocation_sha256"],
                         "2408c049234067d9683de9d3a5f729066720650527cac26073b2930e6ed98d76")
        self.assertFalse(any(a["class_intersections"].values()))
        for t in catalog():
            _, positives = compile_rule(canon(t.rule()))
            self.assertTrue(all(bool(positives >> w & 1) == label(t,w) for w in range(1 << t.width)))

    def test_recurrence_and_paired_distractors(self):
        short, long, *_ = episodes(catalog()[-1])
        for arm in ARMS:
            steps = run_episode(short, arm)
            if arm == "adaptive":
                self.assertEqual(steps, run_episode(short, "recurrent"))
                self.assertEqual([s["target"] for s in steps], [s["target"] for s in run_episode(long, arm)])
            for step in steps:
                self.assertEqual(set(step["input"]), {"rule", "evidence", "remaining", "records"})
        request = Session(short, 4).request()
        self.assertEqual(Policy("adaptive").decide(request["input"]),
                         Policy("recurrent").decide(request["input"]))
