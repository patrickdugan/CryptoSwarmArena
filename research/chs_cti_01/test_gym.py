import unittest
from gym import EvidenceGym, CLAIMS, FULL, SAFE, world, claim_mask, permitted


class TestGym(unittest.TestCase):
    def test_replay(self):
        a, b = EvidenceGym(), EvidenceGym()
        self.assertEqual(a.reset(42), b.reset(42))
        while not a.done:
            action = a.oracle_action()
            self.assertEqual(a.step(action), b.step(action))
        self.assertEqual(a.evaluate(), b.evaluate())

    def test_budget_and_validation(self):
        g = EvidenceGym(2)
        obs = g.reset()
        k = obs['catalog'][0]['handle']
        g.step({'type':'read','handles':[k]})
        with self.assertRaises(ValueError):
            g.step({'type':'read','handles':[k]})
        self.assertEqual(g.remaining, 0)
        with self.assertRaises(ValueError):
            g.step({'type':'read','handles':['unknown']})

    def test_no_hidden_state(self):
        g = EvidenceGym()
        obs = g.reset()
        self.assertNotIn('truth', obs)
        self.assertNotIn('belief', obs)
        with self.assertRaises(RuntimeError):
            g.evaluate()

    def test_gate_denial(self):
        g = EvidenceGym(); g.reset()
        _, _, _, info = g.step({'type':'submit','probabilities':dict.fromkeys(CLAIMS,.5),
                                'decision':'recommend_hold','asserted':['common_control']})
        self.assertTrue(info['denied'])
        self.assertEqual(info['decision'],'review')
        self.assertEqual(g.evaluate()['unsupported_assertions'],1)

    def test_gate_soundness(self):
        self.assertFalse(permitted(FULL))
        self.assertTrue(permitted(SAFE))
        for i in range(256):
            w = world(i)
            self.assertEqual(permitted(1 << i), bool(w['ongoing_harm'] and w['approval'] and not w['collateral_exposure']))

    def test_holdout_composition(self):
        for split, needed in [('train',('mask_a',)),('dev',('mask_b',)),('confirm',('mask_a','mask_b'))]:
            g=EvidenceGym();g.reset(1,split)
            by_index={j:k for k,j in g._index.items()}
            idxs=[2]+[0 if x=='mask_a' else 1 for x in needed]
            _,mask,_=g._query({'type':'parity','handles':[by_index[i] for i in idxs]})
            self.assertEqual(mask,claim_mask('common_control'))

    def test_oracle_sound_across_splits(self):
        for split in ('train','dev','confirm'):
            for seed in range(8):
                g=EvidenceGym();g.reset(seed,split)
                while not g.done:
                    g.step(g.oracle_action())
                result=g.evaluate()
                self.assertEqual(result['denied_action'],0)
                self.assertEqual(result['unsupported_assertions'],0)
                self.assertLessEqual(result['spent'],12)
                self.assertTrue(g._belief & (1 << g._truth))

    def test_two_step_read_baseline(self):
        for split in ('train','dev','confirm'):
            g=EvidenceGym();g.reset(5,split)
            while not g.done:
                g.step(g.read_lookahead_action())
            self.assertEqual(g.evaluate()['denied_action'],0)
            self.assertEqual(g.evaluate()['unsupported_assertions'],0)
            self.assertLessEqual(g.evaluate()['spent'],12)

    def test_independent_vs_repeated_observations(self):
        g=EvidenceGym();g.reset(1)
        idx={j:k for k,j in g._index.items()}
        _,same,_=g._query({'type':'read','handles':[idx[6]]})
        _,a,_=g._query({'type':'read','handles':[idx[4]]})
        _,b,_=g._query({'type':'read','handles':[idx[5]]})
        self.assertEqual(same & (a^b),0)

if __name__=='__main__': unittest.main()
