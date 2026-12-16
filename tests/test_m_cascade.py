import unittest
from itertools import accumulate, product

from experiments.matter import inverter as inv
from experiments.matter import junction
from experiments.matter import m_cascade as m
from experiments.matter import m_network

CASES = tuple(product((0,1,2,None),(False,True)))


class CascadeTests(unittest.TestCase):
    def test_passive(self):
        for i,phase in enumerate(inv.CYCLE):
            state,events = inv.feed(phase,(0,),10)
            self.assertEqual(events,())
            self.assertEqual(inv.feed(state,(),6),(state,()))
            _,trains = m_network.receive(i,m_network.START)
            self.assertTrue(all(len(t)<5 for t in trains))

    def verify(self, phase, positions, outputs, final):
        """Check each gap with the raw pair rule, including silent continuations."""
        for i,t in enumerate(positions):
            stop = positions[i+1] if i+1<len(positions) else t+12
            if stop-t>=10:
                at10,_ = inv.feed(phase,positions,t+10)
                self.assertEqual(inv.feed(at10,(),6),(at10,()))
        state,events = inv.feed(phase,positions,positions[-1]+12)
        self.assertEqual(events,tuple(outputs))
        self.assertEqual(state.lstrip('0'),final)
        self.assertEqual(inv.feed(state,(),6),(state,()))

    def test_source_reset(self):
        for p,h in CASES:
            pulses = sorted(junction.packet(p,h))
            pulses += [30+k for k in accumulate([m.pad(10,g) for g in m.RESET_FIRST])]
            expected = [] if p is None else [junction.WIRE[junction.graph_turn(p,h)]]
            self.verify('202',pulses,expected,'21')

    def test_turn_and_reset(self):
        for turn, delta in (('+',1),('-',-1),('=',0)):
            for gap,port in product((4,10),(0,1,2,None)):
                first = 2*gap+m.pad(10,m.DELAY[turn])
                clock = [first]+[first+14+10*k for k in range(5)]
                pulses = ([] if port is None else [(gap,0,2*gap)[port]])+clock
                q = None if port is None else (port+delta)%3
                out = [] if q is None else [clock[3]+1+(10,0,20)[q]]
                final = {None:'2',0:'21',1:'202',2:'2121'}[q]
                self.verify(m.PHASE[turn],pulses,out,final)
                pulses += [clock[-1]+k for k in accumulate([m.pad(10,g) for g in m.RESET])]
                self.verify(m.PHASE[turn],pulses,out,'21')

    def test_emit(self):
        for phase,templates in m.EMIT.items():
            for r,gaps in enumerate(templates):
                self.assertTrue(2<=len(gaps)<=4 and min(gaps)>=10)
                z = list(accumulate(gaps))
                self.assertEqual((z[-1]+1)%6,r)
                self.verify(phase,z,[z[-1]+1],'2121')

    def check_layout(self,turns):
        (d,origins,clocks),trials,v = m.layout(turns)
        self.assertEqual(d%6,4)
        for (port,hit),rows in trials.items():
            value = port
            for i,row in enumerate(rows):
                if value is not None:
                    value = (junction.graph_turn(value,hit) if not i else
                             (value+{'+':1,'-':-1,'=':0}[turns[i-1]])%3)
                self.assertEqual(row['received'],value)
                self.assertEqual(row['phase'],inv.CYCLE[(3+sum(origins[:i])+v[i])%6])
                if i<len(turns):
                    self.assertGreater(v[i+1]-v[i],row['width'])
                else:
                    self.assertEqual(len(row['events']),int(port is not None))
        return trials

    def test_composition(self):
        for n in (1,2,3):
            for turns in product('+-=',repeat=n):
                self.check_layout(''.join(turns))
        self.check_layout('+++++++')
        self.check_layout('+-==--+')

    def test_tape(self):
        for turns in ('+','-','=', '++','-+','+++'):
            trials = self.check_layout(turns)
            for p,h in CASES:
                self.assertEqual(m.physical(turns,p,h),[row['events'] for row in trials[p,h]])

    def test_api(self):
        self.assertEqual([r['received'] for r in m.experiment()['rows']],[1,2,0,1])
        for arg in (dict(turns=''),dict(turns=None),dict(turns='x'),dict(turns='+'*8),
                    dict(port=True),dict(port=3),dict(hit=1)):
            with self.assertRaises(ValueError):
                m.experiment(**arg)
