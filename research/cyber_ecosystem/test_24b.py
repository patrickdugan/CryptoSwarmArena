import copy
import unittest

import eval as e
import provenance_24b as p
import qualify_24b as q
from rare_event import measure


class QualificationTest(unittest.TestCase):
    def test_frozen_cut(self):
        counts = {.99: [1, 10], .9: [30, 10], .1: [299969, 5]}
        cut = q.threshold(counts)
        self.assertLessEqual(measure(counts, cut)['fpr_wilson95'][1], q.ALPHA)
        self.assertEqual(cut, .9)

    def test_too_few_negatives(self):
        self.assertGreater(q.threshold({.9: [100, 1]}), 1)

    def test_replay_all_families(self):
        for fid in e.FAMILIES:
            for i in range(3):
                c = e.make_case('train', fid, i)
                s = e.Session(c)
                for source in c['allowed']:
                    if s.spent + e.COST[source] <= s.budget:
                        s.query(source)
                chain = p.seal(c, s.receipts)
                r = p.verify(c, chain)
                self.assertEqual(r['observed'], s.obs)
                self.assertEqual(r['remaining'], s.budget-s.spent)
                self.assertEqual(len(r['unique']), len({e.CANON[k] for k in s.obs}))

    def test_tamper_and_rehash(self):
        c = e.make_case('train', '21', 0)
        s = e.Session(c)
        s.query(c['allowed'][0])
        chain = p.seal(c, s.receipts)
        bad = copy.deepcopy(chain)
        bad[0]['value'] ^= 1
        with self.assertRaises(ValueError):
            p.verify(c, bad)
        bad[0]['hash'] = p.digest({k: v for k, v in bad[0].items() if k != 'hash'})
        with self.assertRaises(ValueError):
            p.verify(c, bad)

    def test_reject_denied_receipt(self):
        c = e.make_case('train', '21', 0)
        with self.assertRaises(ValueError):
            p.seal(c, [{'status': 'denied'}])

    def test_duplicate_origin(self):
        c = e.make_case('train', '15', 0)
        r = p.verify(c, [])
        self.assertEqual(len(r['observed']), 2)
        self.assertEqual(len(r['unique']), 1)

    def test_independent_regime_replay(self):
        self.assertEqual(q.simulate(q.DEV[0], 32, 2, 'dev'), q.simulate(q.DEV[0], 32, 2, 'dev'))
        self.assertNotEqual(q.simulate(q.DEV[0], 32, 2, 'dev'), q.simulate(q.DEV[0], 32, 2, 'confirm'))


if __name__ == '__main__':
    unittest.main()
