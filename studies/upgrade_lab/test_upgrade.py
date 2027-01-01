"""Regression checks and small exhaustive oracles. Run with Python assertions enabled."""
import itertools
import random
import unittest
import numpy as np
from intervals import Support, INF, reachable, bias_possible, inertial_bounds
from path_bounds import forward_motion, endpoint_cap, distance_path


class StudyTests(unittest.TestCase):
    def test_oracle(self):
        # Independent integer enumeration. Endpoints and allowed changes are integral.
        r = random.Random(414)
        for length in range(1,9):
            paths = np.array(list(itertools.product((-1,0,1),repeat=length)))
            for rate in (0,1):
                for budget in (0,1,2):
                    valid = (np.abs(np.diff(paths,axis=1))>rate).sum(1)<=budget
                    for _ in range(4):
                        lo,hi = np.array([sorted(r.choices([-1,0,1],k=2)) for t in range(length)]).T
                        x = np.array(r.choices([-1,0,1],k=length))
                        feasible = paths[valid & ((lo<=paths)&(paths<=hi)).all(1)]
                        possible,validity = bias_possible(lo[None,:],hi[None,:],x[None,:],x[None,:],
                                                         budget=budget,rate=rate)
                        self.assertTrue((validity==(len(feasible)>0)).all())
                        np.testing.assert_array_equal(possible[0],(feasible==x).any(0))

    def test_bad_problem(self):
        with self.assertRaises(ValueError):
            reachable(np.zeros((1,0)),np.zeros((1,0)),2,0)
        with self.assertRaises(ValueError):
            reachable(np.ones((2,2)),np.zeros((2,2)),-1,0)

    def test_changes_and_travel(self):
        shape=(1,4)
        speed=np.arange(41)*100000+9000000
        changes=np.diff(speed).reshape(1,4,10)
        distance=speed[1:].reshape(1,4,10).sum(2)//10
        base=Support(np.zeros(shape,dtype=np.int64),np.full(shape,INF),np.array([[True]]))
        fit=inertial_bounds(base,distance,changes,np.ones(shape,dtype=bool),0)
        np.testing.assert_array_equal(fit.low[0],speed[10::10]-320000)
        np.testing.assert_array_equal(fit.high[0],speed[10::10]+320000)
        self.assertTrue(fit.ok.all())

    def test_missing_does_not_add_sensor_information(self):
        shape=(2,6)
        base=Support(np.full(shape,25),np.full(shape,100),np.ones((2,1),dtype=bool))
        fit=inertial_bounds(base,np.full(shape,INF),np.full((*shape,10),324565),
                           np.zeros(shape,dtype=bool),0)
        np.testing.assert_array_equal(fit.low,base.low)
        np.testing.assert_array_equal(fit.high,base.high)

    def test_reject_conflict(self):
        base=Support(np.full((1,2),8000000),np.full((1,2),9000000),np.array([[True]]))
        result=inertial_bounds(base,np.full((1,2),20000000),np.zeros((1,2,10),dtype=int),
                               np.ones((1,2),dtype=bool),0)
        self.assertFalse(result.ok.any())

    def test_future_invariance(self):
        z=np.full((2,4),12000000)
        a=np.zeros((2,4,10),dtype=np.int64)
        mask=np.ones(z.shape,dtype=bool)
        r=forward_motion(z,z,a,mask,20000)
        z[:,2:]=1000000
        s=forward_motion(z,z,a,mask,20000)
        for x,y in ((r.low,s.low),(r.high,s.high),(r.ok,s.ok)):
            np.testing.assert_array_equal(x[:,:2],y[:,:2])
        self.assertFalse(s.ok[:,-1].any())

    def test_endpoint_cap(self):
        r=np.random.default_rng(446)
        minimum=r.integers(0,15,(6,9,10))
        for k in (0,10):
            dist=3*np.abs(np.arange(1,11)-k)
            limit=minimum.sum(2)+r.integers(1,31,size=(6,9))
            hi=endpoint_cap(minimum,dist,limit)
            self.assertTrue((np.maximum(minimum,hi[:,:,None]-dist).sum(2)>=limit).all())
            self.assertTrue((np.maximum(minimum,hi[:,:,None]-1-dist).sum(2)<limit).all())

    def test_distance_intersection(self):
        lo=np.zeros((2,23),dtype=np.int64)
        hi=np.full_like(lo,13000000)
        dist=np.array([[10000000,11000000],[40000000,41000000]])
        r=distance_path(lo,hi,dist)
        np.testing.assert_array_equal(r.ok[:,0],[True,False])
        self.assertLess(int(r.high[0,0]),13000000)

if __name__=='__main__':
    unittest.main()
