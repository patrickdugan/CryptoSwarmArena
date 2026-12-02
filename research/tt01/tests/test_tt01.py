import itertools, unittest
import tt01 as t
import verify as v

class TT01(unittest.TestCase):
    def test_independent_oracles(self):
        for f in t.FAMILIES:
            for variant in range(8):
                self.assertEqual(v.independent_mask(f,variant),t.label_mask(f,variant))
    def test_public_template_content_disjoint(self):
        fingerprints=[]
        for f in t.FAMILIES:
            for variant in range(8):
                d=t.spec(f,variant); d.pop('variant'); fingerprints.append(t.receipt(d))
        self.assertEqual(len(fingerprints),len(set(fingerprints)))
    def test_train_confirm_exact_truth_table_disjoint(self):
        for f in t.FAMILIES:
            self.assertFalse({t.label_mask(f,i) for i in range(4)} & {t.label_mask(f,i) for i in range(6,8)})
    def test_episode_counts_and_world_uniformity(self):
        for f in t.FAMILIES:
            for split,(size,variants) in t.SPLITS.items():
                rows=list(t.split_episodes(f,split)); self.assertEqual(len(rows),size)
                self.assertEqual(len({e['episode_id'] for e in rows}),size)
                self.assertEqual({e['variant'] for e in rows},set(variants))
                from collections import Counter
                c=Counter((e['variant'],e['world']) for e in rows)
                self.assertEqual(len(c),len(variants)*t.WORLDS)
                self.assertEqual(set(c.values()),{size//(len(variants)*t.WORLDS)})
    def test_partial_observation_exactness(self):
        for assignment in itertools.product((-1,0,1),repeat=t.N):
            k=sum(1<<j for j,x in enumerate(assignment) if x!=-1); u=sum(1<<j for j,x in enumerate(assignment) if x==1)
            expected=sum(1<<w for w in range(t.WORLDS) if all(x==-1 or x==((w>>j)&1) for j,x in enumerate(assignment)))
            self.assertEqual(t.possible(k,u),expected)
    def test_bounded_policies_safe_and_query_budget(self):
        for f in t.FAMILIES:
            for variant in (0,6,7):
                for w in range(t.WORLDS):
                    for mode,(budget,policy) in t.MODES.items():
                        known=1<<(w%t.N); values=w&known
                        r=t.inspect(f,variant,known,values,w,budget,policy)
                        self.assertLessEqual(len(r['queries']),budget)
                        self.assertEqual(len({j for j,_ in r['queries']}),len(r['queries']))
                        if r['answer'] is not None: self.assertEqual(r['answer'],t.oracle(f,variant,w))
                        if mode=='full': self.assertEqual(r['answer'],t.oracle(f,variant,w))
    def test_optimal_expected_coverage_dominates_fixed(self):
        # For uniform completion distributions, the DP optimizes abstention probability.
        def fixed(f,var,k,u,b):
            a,z=t.counts(f,var,k,u)
            if not a or not z: return 0.
            if not b: return 1.
            j=next(j for j in range(t.N) if not k&1<<j); k|=1<<j
            return (fixed(f,var,k,u,b-1)+fixed(f,var,k,u|1<<j,b-1))/2
        for f in t.FAMILIES:
            for var in range(8):
                for j in range(t.N):
                    for u in (0,1<<j):
                        self.assertLessEqual(t.expected_unresolved(f,var,1<<j,u,3),fixed(f,var,1<<j,u,3))
    def test_benign_arithmetic_terms(self):
        for name,values in t.TERMS.items():
            self.assertEqual(values,tuple(v.arithmetic_term(name,x)%4 for x in range(4)))
    def test_known_safety_example(self):
        # Confirm context policy: exact scope and receipt together with other checks.
        self.assertFalse(t.oracle(9,6,0b11111))
        self.assertTrue(t.oracle(9,6,0b01111))

if __name__=='__main__': unittest.main()
