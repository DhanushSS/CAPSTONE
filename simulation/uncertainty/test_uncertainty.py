"""Run with the pinned environment. These tests never rewrite a recorded output."""
import itertools,unittest
from rules import Slot,NAMES,direction,inspect,classify,add
from experiment import visible,streams,transform
from timing import unanimous,methods
U='unknown'
def choose(s,m='proposed'):
    return classify(U,s)[NAMES.index(m)]
def make(journal='YYYYYY',a=12000000,r=12000000,refs=(8000000,)*6):
    return [Slot(a,r,z,l) for l,z in zip(journal,refs)]
def gap(journal='YNNNNN',**kwargs):
    return make(journal=journal,r=None,**kwargs)

class Limits(unittest.TestCase):
    def test_integer_margin(self):
        for s in (-1,1):
            self.assertEqual(direction(s*320000,s*400000,0),0)
            self.assertEqual(direction(s*320001,s*400000,0),s)
    def test_same_side(self):
        self.assertEqual(direction(-600000,600000,0),0)
        self.assertEqual(direction(500000,200000,0),0)
    def test_error_box(self):
        for a,b,c in itertools.product((-120000,0,120000),(-120000,0,120000),(-200000,0,200000)):
            self.assertEqual(direction(a,b,c),0)
    def test_absent(self):
        for i in range(3):
            v=[500000,500000,0];v[i]=None
            self.assertEqual(direction(*v),0)
    def test_one_bad_reading(self):
        x=make(refs=(12000000,)*5+(8000000,))
        self.assertEqual(choose(x,'previous'),'shared')
        self.assertEqual(choose(x),U)
    def test_two_bad_readings_exhaustive(self):
        for ids in itertools.combinations(range(1,6),2):
            for other in itertools.product([8000000,15000000,None],repeat=2):
                refs=[12000000]*6
                for i,v in zip(ids,other):refs[i]=v
                self.assertEqual(choose(make(refs=refs)),U)
    def test_three_signed_votes(self):
        self.assertEqual(choose(make(refs=(None,8000000,15000000,8000000,15000000,8000000))),'shared')
        self.assertEqual(choose(make(refs=(None,8000000,15000000,None,15000000,8000000))),U)
    def test_one_tick_stale(self):
        x=[Slot(i*500000,i*500000,(i-1)*500000,'Y') for i in range(6)]
        self.assertEqual(choose(x,'vote_only'),'shared')
        self.assertEqual(choose(x),U)
    def test_three_ticks_stale(self):
        x=[Slot(i*500000,i*500000,(i-3)*500000,'Y') for i in range(4,10)]
        self.assertEqual(choose(x),'shared')
        self.assertTrue(unanimous(x,1))
        self.assertFalse(unanimous(x,3))
    def test_uncertain_alignment(self):
        x=make();x[0]=x[0]._replace(radio=None)
        self.assertTrue(unanimous(x,1))
        self.assertFalse(unanimous(x,3))
    def test_persistent_vehicle_ambiguity(self):
        def observed(v_a,v_b,shared,wrong):
            v=v_b if shared else v_a
            return make(a=v,r=v,refs=((v_b if wrong else v_a),)*6)
        first=observed(12000000,8000000,False,True)
        other=observed(8000000,12000000,True,False)
        self.assertEqual(first,other)
        self.assertEqual(choose(first),'shared')
        self.assertEqual(methods(U,first)[-1],'shared')
        self.assertEqual(choose(first,'log_only'),U)
    def test_no_injection_metadata(self):
        self.assertEqual(Slot._fields,('local','radio','ref','log'))
    def test_preservation(self):
        for b in ('normal','outage','shared','external','local','dual','cadence'):
            for evidence in [gap(),make()]:
                self.assertEqual(set(classify(b,evidence)),{b})
                self.assertEqual(set(methods(b,evidence)),{b})
    def test_conflicting_reasons(self):
        self.assertEqual(add(U,True,True),U)
        self.assertEqual(add(U,False,False),U)

class Journal(unittest.TestCase):
    def test_adjacent_silence(self):
        self.assertEqual(choose(gap('Y?NN??')),'outage')
        self.assertEqual(choose(gap('Y?NN??'),'three_logged'),U)
        self.assertEqual(choose(gap('YN?N?N')),U)
    def test_missing_does_not_mean_silent(self):
        self.assertEqual(choose(gap('Y?????')),U)
        self.assertEqual(choose(gap('Y?????'),'missing_as_silent'),'outage')
    def test_emission_veto(self):
        self.assertEqual(choose(gap('YNN?Y?')),U)
    def test_receipt_veto(self):
        x=gap();x[1]=x[1]._replace(radio=12000000)
        self.assertEqual(choose(x),U)
    def test_local_requirement(self):
        self.assertEqual(choose(gap(a=None)),U)
    def test_false_log_counterexample(self):
        # A complete loss of receipts plus false claims of silence can mimic an outage.
        self.assertEqual(choose(gap('NNNNNN')),'outage')
    def test_cadence(self):
        for start in ['NYNYN','YNYNY']:
            for mask in itertools.product([False,True],repeat=5):
                text='?'+''.join('?' if h else k for h,k in zip(mask,start))
                self.assertEqual(choose(gap(text)),U)
    def test_shape(self):
        with self.assertRaises(ValueError):inspect(make()[:-1])
        with self.assertRaises(ValueError):inspect(gap('YNXNNN'))
        with self.assertRaises(ValueError):unanimous(make(),2)

class Clock(unittest.TestCase):
    def test_cutoff(self):
        x=[(1100,1,2,1100,1101,1101,3,'Y')]
        self.assertEqual(visible(x,1100,'clear')[0],Slot(1,2,None,'Y'))
        self.assertEqual(visible(x,1100,'busy')[0],Slot(1,None,None,'Y'))
    def test_loss(self):
        self.assertEqual(visible([(-2,1,2,-1,-1,-1,3,'?')],1100,'busy')[0],Slot(None,None,None,'?'))
    def test_nested_random_stream(self):
        r=streams(612004)
        self.assertEqual(r,streams(612004))
        self.assertNotEqual(r,streams(612005))
        self.assertNotEqual(r[0],r[1])
    def test_true_age_hidden(self):
        x=[(5,500,101,500,102,550,560,570,1,2,3,4,5,6)]
        for c,v in [('clean',1),('age_100',3),('age_300',5)]:
            evidence=transform(x,streams(614005),c)
            self.assertEqual(visible(evidence,1100,'clear')[0],Slot(101,102,v,'Y'))

if __name__=='__main__':unittest.main()
