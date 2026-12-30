"""Two complete speed-rule examples with an actual healthy middle tick."""
import unittest
from experiment import compare_rules
from motion import first_conflict, minimum_gap, Reading, adjudicate, U,S


def gap_case(from_tick,through_tick,endpoint_noise=False):
    # The target moves at 20 m/s. The other car moves at 22 m/s. All packets
    # carry target position and a +1 m/s bias during the eight-tick review.
    track=[]
    rows=[]
    for i in range(101):
        x=2_000_000*i
        err=0
        if endpoint_noise:
            err={0:1_500_000,1:-1_500_000,99:1_500_000,100:-1_500_000}.get(i,0)
        primary=20_000_000 if from_tick<=i<=through_tick or i==0 else 22_000_000
        track.append(Reading(x+err,primary))
        if 43<=i<=50:
            rows.append(dict(local=primary,radio=primary,reference=21_000_000,
                             track_x=x+err,track_y=0,packet_x=x,packet_y=0))
    return track,rows


class FullExamples(unittest.TestCase):
    def test_ninety_eight_tick_gap(self):
        track,rows=gap_case(2,99,True)
        self.assertEqual(compare_rules(rows),(S,U,U))
        l,r=[first_conflict(track,50,d) for d in (-1,1)]
        self.assertEqual((l.width,r.width,minimum_gap(l,r)),(50,50,99))
        self.assertEqual(adjudicate(U,S,U,track,50,reliable_motion=True,minimum_healthy_ticks=98),(U,0))
        self.assertEqual(adjudicate(U,S,U,track,50,reliable_motion=True,minimum_healthy_ticks=99),(S,50))
        self.assertEqual((l.excess,r.excess),(680_000,680_000))

    def test_one_second_gap_at_boundary(self):
        track,rows=gap_case(41,50)
        self.assertEqual(compare_rules(rows),(S,U,U))
        self.assertEqual(track[50].speed,20_000_000)
        self.assertEqual(adjudicate(U,S,U,track,50,reliable_motion=True,minimum_healthy_ticks=10),(U,0))
        self.assertEqual(adjudicate(U,S,U,track,50,reliable_motion=True,minimum_healthy_ticks=99)[0],S)

    def test_no_claim_without_a_prior_candidate(self):
        track,rows=gap_case(2,99,True)
        for r in rows:
            r['reference']=r['local']
        self.assertEqual(compare_rules(rows),(U,U,U))
        self.assertEqual(adjudicate(U,U,U,track,50,reliable_motion=True,minimum_healthy_ticks=99),(U,0))


if __name__=='__main__':
    unittest.main()
