from policy import OnsetWindow,NS,Action,BASE
from test_policy import observe
import unittest

class OnsetTests(unittest.TestCase):
    def test_observed_drop_required_for_extension(self):
        for initial in [0.,3.99,4.,10.]:
            ep=OnsetWindow(hold=.98)
            observe(ep,0,.02,speed=initial)
            self.assertEqual(observe(ep,NS,BASE).action,Action.REVIEW)
            self.assertEqual(observe(ep,2*NS).action,Action.REVIEW if initial>=4 else Action.ALLOW)
            self.assertEqual(observe(ep,3*NS,.99).action,Action.QUARANTINE)
    def test_gap_clears_evidence(self):
        ep=OnsetWindow()
        observe(ep,0,.01,speed=9)
        observe(ep,NS,BASE)
        self.assertEqual(observe(ep,2*NS).action,Action.REVIEW)
        observe(ep,5*NS,BASE)
        self.assertEqual(observe(ep,6*NS).action,Action.ALLOW)
    def test_alias_does_not_share_transition(self):
        ep=OnsetWindow()
        observe(ep,0,.1,speed=13,alias=0)
        observe(ep,NS,BASE,alias=1)
        self.assertEqual(observe(ep,2*NS,alias=1).action,Action.ALLOW)
