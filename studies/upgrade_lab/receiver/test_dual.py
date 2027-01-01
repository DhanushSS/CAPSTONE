"""Cross-check the exploratory motion and stop windows."""
import unittest
from policy import DualWindow,Action,NS,CARRY,BASE
from test_policy import observe

class DualTests(unittest.TestCase):
    def test_moving_confirmation(self):
        ep=DualWindow(hold=.98)
        for i,q in enumerate([BASE,CARRY,BASE,CARRY,CARRY,CARRY,CARRY]):
            d=observe(ep,i*NS,q,speed=12)
            self.assertEqual(d.action,Action.ALLOW if i in (1,6) else Action.REVIEW)
        self.assertEqual(observe(ep,7*NS,.99,speed=12).action,Action.QUARANTINE)
    def test_stop_resets_moving_evidence(self):
        ep=DualWindow()
        for i in [0,1]:observe(ep,i*NS,BASE,speed=1)
        self.assertEqual(observe(ep,2*NS,speed=0).action,Action.ALLOW)
        self.assertEqual(observe(ep,3*NS,speed=1).action,Action.ALLOW)
        observe(ep,4*NS,BASE,speed=0)
        for i in range(5,20):
            self.assertEqual(observe(ep,i*NS).action,Action.REVIEW)
        self.assertEqual(observe(ep,20*NS).action,Action.ALLOW)
    def test_moving_history_cannot_cross_gap_or_alias(self):
        ep=DualWindow()
        for i in [0,1]:observe(ep,i*NS,BASE,speed=.2)
        self.assertEqual(observe(ep,2*NS,speed=.2,alias=1).action,Action.ALLOW)
        self.assertEqual(observe(ep,4*NS,speed=.2).action,Action.ALLOW)
    def test_same_send_not_two_highs(self):
        ep=DualWindow()
        observe(ep,0,BASE,speed=1)
        observe(ep,100,BASE,speed=1,delay=100)
        self.assertEqual(observe(ep,NS,speed=1).action,Action.ALLOW)
