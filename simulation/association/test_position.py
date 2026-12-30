"""Portable rule checks with no third-party dependencies."""
from pathlib import Path
import itertools,json,unittest
from position import Observation,decide,detail,sign
from exclude import excludes,target_interval,classify,for_review,ERR,SPACE
HERE=Path(__file__).resolve().parent
U='unknown'
def example(x=0,px=0,ref=9000000):
    return [Observation(12000000,12000000,ref,x,px,'Y') for _ in range(8)]
class Longitudinal(unittest.TestCase):
    def test_strict_margin(self):
        self.assertEqual(sign(320000,320001,0),0)
        self.assertEqual(sign(-320001,-320001,0),-1)
    def test_unknown_speed(self):
        self.assertEqual(sign(None,1000000,0),0)
    def test_wrong_vehicle(self):
        self.assertEqual(decide(U,example(px=3000001))[-1],U)
    def test_distance_boundary(self):
        self.assertEqual(decide(U,example(px=3000000))[-1],'shared')
    def test_missing_tracks_do_not_certify(self):
        v=decide(U,example(x=None))
        self.assertEqual((v[2],v[-1]),('shared',U))
    def test_unobserved_ages_remain_possible(self):
        x=example();x[0]=x[0]._replace(track_x=None,local=9000000)
        self.assertEqual(detail(x,3)[0][-1],0)
    def test_impossible_age_pruned(self):
        x=example();x[0]=x[0]._replace(track_x=5000000,local=9000000)
        self.assertEqual(detail(x,3)[0][-1],1)
        self.assertEqual(detail(x,3)[0][1],0)
    def test_log_missing(self):
        x=[v._replace(radio=None,log='?') for v in example()]
        self.assertEqual(set(decide(U,x)),{U})
    def test_journal(self):
        x=[v._replace(radio=None,log='N') for v in example()]
        self.assertEqual(set(decide(U,x)[1:]),{'outage'})
    def test_preserve(self):
        for k in ('normal','shared','dual','local','external','cadence','outage'):
            self.assertEqual(set(decide(k,example())),{k})
    def test_typed_inputs(self):
        with self.assertRaises(ValueError):decide(U,example()[:-1])
        self.assertEqual(Observation._fields,('local','radio','reference','track_x','packet_x','log'))
class Exclusion(unittest.TestCase):
    def test_missing_or_inconsistent(self):
        self.assertIsNone(target_interval([None,None]))
        self.assertIsNone(target_interval([0,3000001]))
        self.assertFalse(excludes(None,0,SPACE))
        self.assertFalse(excludes((0,0),None,SPACE))
    def test_intersection(self):
        self.assertEqual(target_interval([-ERR,None,ERR]),(0,0))
    def test_exact_boundary(self):
        self.assertFalse(excludes((0,0),2100000,SPACE))
        self.assertTrue(excludes((0,0),2099999,SPACE))
        self.assertFalse(excludes((0,0),-2100000,SPACE))
    def test_extreme_values_grid(self):
        vals=[-ERR,-500000,0,500000,ERR]
        for d in (SPACE,-SPACE,4000000,-4000000):
            for a,b,c,v in itertools.product(vals,repeat=4):
                self.assertFalse(excludes(target_interval([a,b,c,None]),d+v,SPACE))
    def test_symmetric(self):
        for x in [0,900000,1800000]:
            self.assertEqual(excludes((-1000,2000),x,SPACE),excludes((-2000,1000),-x,SPACE))
    def test_one_versus_three(self):
        x=example()
        lat=[(0,1200000)]*7+[(0,0)]
        self.assertEqual(classify(U,x,lat,SPACE),('shared','shared',U))
    def test_certified_vote_must_agree(self):
        x=example()
        x[-1]=x[-1]._replace(reference=16000000)
        self.assertEqual(classify(U,x,[(0,1200000)]*7+[(0,0)],SPACE),('shared',U,U))
    def test_wrong_identity_also_bound(self):
        x=example()
        self.assertEqual(classify(U,x,[(1500000,2100000)]*8,SPACE),('shared',U,U))
    def test_open_premises(self):
        for mask in itertools.product([False,True],repeat=3):
            v=for_review(U,example(),[(0,0)]*8,separation=SPACE,independent=mask[0],paired=mask[1],fixed=mask[2])
            self.assertEqual(v,'shared' if all(mask) else U)
    def test_no_geometry(self):
        self.assertEqual(for_review(U,example(),[(0,0)]*8,independent=True,paired=True,fixed=True),U)
    def test_inherited(self):
        for b in ('outage','dual','local','normal'):
            self.assertEqual(classify(b,example(),[(0,0)]*8,SPACE),(b,b,b))
    def test_invalid_bound_counterexample(self):
        # Real separation 2.8 m, measured difference 0.5 m. Claiming 3.6 m would certify a wrong packet.
        self.assertFalse(excludes(target_interval([1100000]),1600000,2800000))
        self.assertTrue(excludes(target_interval([1100000]),1600000,SPACE))
    def test_replay_archived_examples(self):
        for stage in ('results','parallel_results','fresh_results'):
            items=json.loads((HERE/stage/'examples.json').read_text())
            for obj in items.values():
                r=obj['row'];x=[Observation(**v) for v in obj['observed']]
                base=decide(r['review'],x)
                self.assertEqual((base[2],base[-1]),(r['prior'],r['aligned']))
                if stage!='results':
                    xy=classify(base[1],x,obj['lateral'],SPACE)
                    self.assertEqual(xy[0],r['two_axes'])
                    if stage=='fresh_results':self.assertEqual(xy[1:],(r['one'],r['three']))
if __name__=='__main__':unittest.main()
