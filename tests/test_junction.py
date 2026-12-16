import unittest
from itertools import product

from experiments.matter import catalyst
from experiments.matter import inverter
from experiments.matter import junction as j

CASES = tuple(product(range(3),(False,True)))


class JunctionTests(unittest.TestCase):
    def test_isolated_node(self):
        self.assertEqual(j.search_ports(),{0:(26,22),5:(30,26),13:(22,30)})
        for p,hit in CASES:
            out = j.graph_turn(p,hit)
            self.assertEqual(j.experiment(p,hit,mode='node')['wire'],[j.WIRE[out]])
            self.assertEqual(j.experiment(p,hit,mode='empty')['wire'],[])
            for mode in ('node','chain'):
                seed = j.tape(p,hit,0,mode)
                self.assertEqual(list(inverter.frames(seed,148)),list(catalyst.cells(seed,148)))

    def test_delay_certificate(self):
        for p,hit in CASES:
            slot = j.WIRE[j.graph_turn(p,hit)]
            pos = j.inputs(p,hit,0,'chain')
            a,out = inverter.feed('202',pos,49)
            self.assertEqual(out,(slot,))
            self.assertEqual(a.lstrip('0'),'221')
            b,out = inverter.feed('21',{slot},49)
            self.assertEqual(out,())
            self.assertEqual(b,{26:'002202',22:'02',30:'01'}[slot])
            for x in (a,b):
                self.assertEqual(inverter.feed(x,set(),6),(x,()))
            state = '202'
            for i in range(91):
                state,_ = inverter.sweep(state,int(i in pos))
                self.assertLessEqual(len(state),26)
            self.assertEqual(inverter.feed('202',pos,91)[1],(slot,*j.PROBES))

    def test_spacing_certificate(self):
        for phase in inverter.CYCLE:
            good = []
            for slot,target in zip(j.WIRE,j.REPLY):
                waiting,out = inverter.feed(phase,{slot},49)
                self.assertEqual(out,())
                self.assertEqual(inverter.feed(waiting,(),6),(waiting,()))
                x = phase
                for i in range(106):
                    x,_ = inverter.sweep(x,int(i in (slot,*j.PROBES)))
                    self.assertLessEqual(len(x),13)
                good.append(inverter.feed(phase,{slot,*j.PROBES},106)[1]==(target,))
            self.assertEqual(all(good),phase=='21')
        for d,wait in product(range(56,81,2),(0,3)):
            matches=[]
            for p,hit in CASES:
                r = j.experiment(p,hit,wait,distance=d)
                self.assertEqual(r['sent'],r['graph'])
                matches.append(r['received']==r['sent'])
            self.assertEqual(all(matches),(d-56)%12==0)

    def test_memory(self):
        for p,hit in CASES:
            out = j.graph_turn(p,hit)
            for wait in (0,1,16):
                r = j.experiment(p,hit,wait)
                self.assertEqual(r['stored'],('00022220000','00002012200','00000000100')[out])
                self.assertEqual(r['probes'],[s+6*wait for s in j.PROBES])
                self.assertEqual(r['reply'],[j.REPLY[out]+6*wait])
                self.assertEqual(r['outputs'],[r['slots'][out]])
                for mode in ('hold','no_node','no_memory'):
                    control = j.experiment(p,hit,wait,mode)
                    self.assertIsNone(control['received'])
                    if mode=='hold':
                        self.assertEqual(control['stored'],r['stored'])
                        self.assertEqual(control['reply'],[])
            seed = j.tape(p,hit,100,'chain')
            rows = list(inverter.frames(seed,748))
            self.assertEqual(j.measure(rows,14,0,690),[j.REPLY[out]+600])

    def test_probes(self):
        for slot,target in zip(j.WIRE,j.REPLY):
            for k,probe in enumerate(j.PROBES):
                out=inverter.feed('21',{slot,*j.PROBES[:k+1]},110)[1]
                self.assertEqual(out,(target,) if probe>=target-1 else ())
                if probe<target:
                    missing = {slot,*j.PROBES}-{probe}
                    self.assertNotIn(target,inverter.feed('21',missing,110)[1])

    def test_isolated_memory_and_recorded_channel(self):
        for p,hit in CASES:
            dest = j.graph_turn(p,hit)
            self.assertEqual(j.memory_response(dest)[1],(j.REPLY[dest],))
            # The same read train is present for every stored value.
            # Replay just these five signals with the routing M removed.
            pos = {0,9}|{2*(j.BASE+i)+1 for i in (j.WIRE[dest],*j.PROBES)}
            seed = ''.join('1' if x in pos else '0' for x in range(max(pos)+1))
            control = inverter.frames(seed,148)
            actual = inverter.frames(j.tape(p,hit,0,'chain'),148)
            for h,(a,b) in enumerate(zip(actual,control)):
                # Behind the channel, once the left M has formed.
                if h>=14:
                    self.assertEqual({x:v for x,v in a.items() if x<=h},
                                     {x:v for x,v in b.items() if x<=h})

    def test_invalid(self):
        for kw in (dict(port=True),dict(port=3),dict(hit=1),dict(mode='wrong'),
                   dict(wait=17),dict(distance=57)):
            with self.assertRaises(ValueError):
                j.experiment(**kw)
