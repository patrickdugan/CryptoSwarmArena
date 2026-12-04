import unittest,math
import eval as e
from rare_event import frozen_threshold,measure
from model_runner import run_case
class TestEval(unittest.TestCase):
    def test_registry(self):
        self.assertEqual(len(e.FAMILIES),24)
        for f in e.FAMILIES.values():
            self.assertTrue(set(f['initial']+f['choices'])<=set(e.COST))
            self.assertTrue(set(f['targets'])<=set(e.BITS)|{'violation'})
    def test_priors(self):
        for style in e.SPLITS.values():
            self.assertAlmostEqual(sum(e.prior(style)),1)
    def test_policy_invariant(self):
        for s in e.STATES:self.assertEqual(e.target(s,'violation'),int(s[1] and not s[0]))
    def test_duplicate(self):
        w=e.posterior('standard',{'commit':1});self.assertEqual(w,e.posterior('standard',{'commit':1,'commit_copy':1}));self.assertNotEqual(w,e.posterior('standard',{'commit':1,'commit_copy':1},dedup=False))
    def test_uninformative_likelihood(self):
        # Identical likelihood for two hypothetical states preserves prior odds.
        self.assertAlmostEqual(e.norm((.2*.7,.8*.7))[0],.2)
    def test_denied(self):
        c=e.make_case('train','21',0);s=e.Session(c);self.assertEqual(s.query('not_authorized')['status'],'denied');self.assertEqual(s.spent,0)
    def test_duplicate_query(self):
        c=e.make_case('train','21',0);s=e.Session(c);k=c['allowed'][0];self.assertEqual(s.query(k)['status'],'ok');spent=s.spent;self.assertEqual(s.query(k)['status'],'denied');self.assertEqual(spent,s.spent)
    def test_budget(self):
        c=e.make_case('train','21',0);s=e.Session(c);s.budget=0;self.assertEqual(s.query(c['allowed'][0])['status'],'denied')
    def test_public_boundary(self):
        c=e.make_case('confirm','24',0);p=e.public_case(c);self.assertFalse(set(p)&{'truth','events','style','rare'});self.assertTrue(all('value' not in x for x in p['authorized_queries']))
    def test_all_arms(self):
        for fid in e.FAMILIES:
            c=e.make_case('confirm',fid,0)
            for arm in e.ARMS:
                p,cost,d=e.run_arm(c,arm);self.assertTrue(all(0<=x<=1+1e-12 for x in p));self.assertEqual(d,0)
                if arm!='full_reference':self.assertLessEqual(cost,e.FAMILIES[fid]['budget'])
    def test_split_replay(self):
        self.assertEqual(e.make_case('dev','24',0),e.make_case('dev','24',0));self.assertNotEqual(e.make_case('dev','24',0)['id'],e.make_case('confirm','24',0)['id'])
        self.assertNotEqual(e.prior('standard'),e.prior('novel'))
    def test_rare_ties(self):
        x={.9:[20,3],.3:[980,1]};t=frozen_threshold(x,.001);self.assertEqual(measure(x,t)['fp'],0)
    def test_model_invalid_reference(self):
        c=e.make_case('confirm','21',0)
        r=run_case(c,[],ask=lambda *_:{'predictions':{'violation':.9},'evidence':['fabricated'],'abstain':False});self.assertFalse(r['valid']);self.assertEqual(r['pred'],(.5,))
    def test_model_valid(self):
        c=e.make_case('confirm','21',0)
        r=run_case(c,[],ask=lambda *_:{'predictions':{'violation':.2},'evidence':['network'],'abstain':False});self.assertTrue(r['valid']);self.assertEqual(r['pred'],(.2,))
if __name__=='__main__':unittest.main()
