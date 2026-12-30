"""Offline tests. Constructed responses stay in memory and are never saved as study data."""
from copy import deepcopy
from pathlib import Path
import json
import unittest
import pair_audit as audit
import review


class Protocol(unittest.TestCase):
    def test_no_future_or_wrong_actor(self):
        table={"vehicle":([10,110000011],{10:(10.,0.),110000011:(17.,1.)})}
        self.assertEqual(audit.asof(table,"vehicle",100000010,100),(10.,0.))
        self.assertIsNone(audit.asof(table,"vehicle",100000011,100))
        self.assertIsNone(audit.asof(table,"other",10,100))

    def test_minimum_difference(self):
        self.assertFalse(audit.discrepancy((5,4),(3,2)))
        self.assertTrue(audit.discrepancy((5,4),(2,2)))

    def test_duplicate_and_conflict(self):
        row=dict(sendTime=100,rcvTime=120,sender_id="a",messageID=1,attacker=0,
                 sender=dict(spd=1,acl=2),receiver=dict(spd=3,acl=4))
        r=audit.audit((k,row) for k in ["b","c","d"])
        self.assertEqual((r["broadcasts"],r["three_plus"],r["three_plus_same_state"]),(1,1,1))
        different=audit.audit([("b",row),("c",dict(row,attacker=1))])
        self.assertEqual(different["same_actor"]["100"]["eligible"],0)
        self.assertEqual(different["conflicting_labels"],1)

    def test_totals(self):
        data=json.loads((review.HERE/"paired_results.json").read_bytes())
        for r in data.values():
            self.assertEqual(sum(r["distinct_recipients_histogram"].values()),r["broadcasts"])
            for m in r["same_actor"].values():
                self.assertEqual(m["paired"]+m["unmatched_positive"]+m["unmatched_negative"]+
                                 r["conflicting_broadcasts"],r["broadcasts"])

    def test_answer_key_separate(self):
        page=review.render()
        self.assertEqual(page,(review.HERE/"VerdictTrace_Reviewer.html").read_bytes())
        self.assertFalse(any(token in page for token in [b'"outcome":',b'"truth":',b"fetch(",b"@@CASES@@"]))
        self.assertEqual(len(set(review.IDS)),10)

    def fixture(self,arm):
        answers=[dict(case=i+1,format=("raw","guided")[(arm+i)%2],choice=r["outcome"],ms=2000)
                 for i,r in enumerate(review.records())]
        return dict(id=("01" if arm else "00")*12,protocol="vt-review-1",arm=arm,answers=answers)

    def test_counterbalance(self):
        out=review.aggregate([self.fixture(0),self.fixture(1)])
        self.assertEqual(out["arm_counts"],[1,1])
        self.assertEqual(out["guided"]["correct"],10)
        self.assertEqual(out["raw"]["unresolved_correct"],2)

    def test_invalid_sessions(self):
        sample=self.fixture(0)
        for sessions in ([],[sample,sample],[dict(sample,arm=1)],[dict(sample,answers=[])]):
            with self.assertRaises(ValueError):
                review.aggregate(sessions)
        modified=deepcopy(sample)
        modified["answers"][2]["ms"]=-1
        with self.assertRaises(ValueError):
            review.aggregate([modified])


if __name__=="__main__":
    unittest.main()
