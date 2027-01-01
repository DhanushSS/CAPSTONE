import unittest
from queue_review import group,NS

class ReviewCases(unittest.TestCase):
    def test_fixed_window_not_rolling(self):
        self.assertEqual(group([(0,12,i*NS,i*NS) for i in range(7)],[True]*7),[[0,1,2,3,4,5],[6]])
    def test_separate_receivers_and_aliases(self):
        rows=[(0,3,0,0),(0,4,1,1),(0,3,NS,NS),(1,3,NS,NS)]
        self.assertEqual(group(rows,[True]*4),[[0,2],[1],[3]])
    def test_missing_or_reordered_observations(self):
        rows=[(0,3,0,0),(0,3,3*NS,3*NS),(0,3,2*NS,4*NS)]
        self.assertEqual(group(rows,[True]*3),[[0],[1],[2]])
    def test_first_flag_and_unflagged_gap(self):
        rows=[(0,2,i*NS,i*NS) for i in range(6)]
        self.assertEqual(group(rows,[False,True,False,False,False,True]),[[1,5]])
        self.assertEqual(group(rows,[False]*6),[])
