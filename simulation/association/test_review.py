"""Exact boundary and counterexample checks prompted by an external text critique."""
import unittest
from position import Observation
from exclude import classify,target_interval,excludes,vote,SPACE
U='unknown'
def sample(left,right,z):
    return [Observation(left,right,z,0,0,'Y')]*8
class Review(unittest.TestCase):
    def test_three_apparent_conflicts_are_not_enough(self):
        x=sample(20000000,20000000,18000000)
        y=[(1500000,2100000)]*8
        self.assertEqual([vote(x,y,i) for i in range(3,8)],[1]*5)
        self.assertEqual(classify(U,x,y,SPACE),('shared',U,U))
    def test_same_vehicle_can_also_fail_to_certify(self):
        # A at 0. Target reports -1.5, packet +1.5. The two intervals span 6 m.
        self.assertFalse(excludes(target_interval([-1500000]*8),1500000,SPACE))
    def test_dropped_speed_premise(self):
        # A actually travels at 20.00. Primary errors exceed the 0.12 limit.
        x=sample(20230000,20240000,19850000)
        self.assertEqual(classify(U,x,[(0,0)]*8,SPACE),('shared',)*3)
    def test_strict_speed_boundary(self):
        x=sample(20120000,20120000,19800000)
        self.assertEqual(classify(U,x,[(0,0)]*8,SPACE),(U,)*3)
    def test_one_certified_vote_outside_speed_bound(self):
        x=sample(20000000,20000000,20000000)
        x[-1]=x[-1]._replace(reference=19000000)
        lat=[(0,0)]*8
        self.assertTrue(excludes(target_interval([0]*8),0,SPACE))
        self.assertEqual(vote(x,lat,7),1)
        self.assertEqual(classify(U,x,lat,SPACE),(U,)*3)
    def test_absent_target_retains_true_alignment(self):
        x=sample(20000000,20000000,18000000)
        x[4]=x[4]._replace(local=18000000,radio=18000000,track_x=None)
        lat=[(0,0)]*8
        lat[4]=(None,0)
        self.assertEqual(vote(x,lat,7),0)
if __name__=='__main__':unittest.main()
