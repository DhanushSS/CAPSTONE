import unittest,io,json
from receiver_demo import ROOT,replay
from predict import predict

class DemoTests(unittest.TestCase):
    def setUp(self):
        self.rows=json.loads((ROOT/'example.json').read_text())
        self.model=json.loads((ROOT/'model.json').read_text())

    def test_excluded_labels(self):
        a,b=io.StringIO(),io.StringIO()
        baseline=replay(self.rows,self.model,a)
        edited=[dict(r,attacker=i%2,sender_id=str(i),messageID=9000+i) for i,r in enumerate(self.rows)]
        self.assertEqual(replay(edited,self.model,b),baseline)
        self.assertEqual(a.getvalue(),b.getvalue())
        self.assertEqual((baseline['delivered'],baseline['review'],baseline['cases']),(24,7,2))
        self.assertEqual(baseline['quarantined'],0)

    def test_invalid_speeds(self):
        self.rows[0]['sender']['spd']=float('nan')
        with self.assertRaises(ValueError):replay(self.rows,self.model,io.StringIO())

    def test_invalid_sequence(self):
        with self.assertRaises(ValueError):replay(self.rows[::-1],self.model,io.StringIO())

    def test_invalid_dimension(self):
        with self.assertRaises(ValueError):predict(self.model,[0.]*25)
