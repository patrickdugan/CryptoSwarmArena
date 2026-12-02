import unittest

from family_graphs24 import F, graph, states
from family_study24 import episode, posterior
from family_smoke24 import example
from graphs24 import digest


class FamilyGraphChecks(unittest.TestCase):
    def test_all_family_model_views_are_lawful_and_replayable(self):
        for family in F:
            view,labels,truth,head=example(family)
            self.assertEqual(len(head),64)
            self.assertEqual(set(view),{"task","relations","gate_semantics","gates","targets","observations"})
            self.assertEqual(set(view["targets"]),set(labels))
            self.assertEqual(len(truth),len(labels))
            self.assertEqual(len(view["observations"]),3)
            for observation in view["observations"]:
                self.assertEqual(set(observation),{"origin","value"})

    def test_all_schedules_and_each_declared_relation(self):
        for split in ("train","dev","confirm"):
            signatures = set()
            for family in F:
                n,schedule,outputs,_ = graph(family,split)
                signatures.add(digest((n,schedule,outputs)))
                by_mask = dict(states(family,split))
                for j in range(n):
                    self.assertTrue(any(y != by_mask[mask[:j]+(1-mask[j],)+mask[j+1:]]
                                        for mask,y in by_mask.items()), (split,family,j))
            self.assertEqual(len(signatures), 24)

    def test_each_origin_survives_replay_with_split_relay(self):
        mask,truth=states("01","confirm")[0]
        catalog=[5,2,6]
        for arm in ("fixed","adaptive"):
            result,head=episode("01","confirm","fixture",4,0,catalog,mask,mask,truth,arm)
            self.assertEqual((result["reads"],result["receipts"],len(head)),(2,3,64))

    def test_posterior_marginalizes_the_unobserved_read(self):
        _,before,_=posterior("24","dev",((1,1),))
        after=[posterior("24","dev",((1,1),(2,v))) for v in (0,1)]
        for j,p in enumerate(before):
            expected=sum(m*ys[j] for m,ys,edges in after)/sum(a[0] for a in after)
            self.assertAlmostEqual(p,expected)
