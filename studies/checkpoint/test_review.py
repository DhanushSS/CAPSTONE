import unittest
from review_record import inspect
from test_checkpoint import BOUNDED,FULL,packets
from checkpoint import U,S


class TestRecordedReview(unittest.TestCase):
    def call(self,arrival,**kw):
        return inspect(U,16000000,16000000,arrival,packets(),50,**kw)

    def test_default_declines(self):
        self.assertEqual(self.call(50).label,U)
        self.assertEqual(inspect('outage',None,None,None,[],10).label,'outage')

    def test_arrival_limits(self):
        for at,status in [(-1,U),(0,S),(100,S),(101,U),(None,U)]:
            self.assertEqual(self.call(at,contract=BOUNDED).label,status)
        for at,status in [(101,S),(1100,S),(1101,U)]:
            self.assertEqual(self.call(at,contract=BOUNDED,late=True).label,status)
        self.assertEqual(self.call(1100,contract=FULL,late=True).extra_wait_ms,1000)

    def test_wait_not_double_counted(self):
        res=inspect(U,16000000,16000000,540,packets(),20,contract=BOUNDED,one_switch=True,late=True)
        self.assertEqual(res.extra_wait_ms,3000)
        self.assertEqual(res.label,S)

    def test_unsupported_input(self):
        with self.assertRaises(ValueError):
            self.call(50,contract=FULL,one_switch=True)
        self.assertEqual(self.call(50,contract=FULL,track={1:(40000000,0)}).label,U)
        self.assertEqual(inspect(U,1,39000000,55,packets(),10,contract=BOUNDED).label,U)

if __name__=='__main__':
    unittest.main()
