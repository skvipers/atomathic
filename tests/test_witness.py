from itertools import product
import json
import unittest

from experiments.logic import branch
from experiments.observers import chaos
from experiments.logic import fib_sensor
from experiments.observers import witness
from experiments.observers import witness_graph as graph
from experiments.observers import witness_lab as lab


class WitnessTests(unittest.TestCase):
    def test_graph_and_diagnosis(self):
        m = graph.joint()
        for v, neighbors in m.graph.items():
            self.assertEqual(len(neighbors), len(set(neighbors)))
            self.assertTrue(all(v in m.graph[w] for w in neighbors))
        record = json.loads(graph.DATA.read_text(encoding='utf-8'))
        self.assertEqual(record['judge']['nodes'], len(m.graph))
        self.assertEqual(record['judge']['cases'], 16*(1+2*m.size))
        self.assertEqual(record['sources'], 192)
        self.assertEqual(record['diagnostic'], [
            dict(mixed=False, cases=384, ambiguous=24),
            dict(mixed=True, cases=384, ambiguous=8)])
        for event, pos in [('normal', 0), ('left', 0), ('right', 5)]:
            run = lab.experiment(2, 0, 0, 'joint', event, pos)
            self.assertEqual(run['verdict'], dict(channel=event, pair=(0, 0)))
            self.assertEqual(run['candidates'][-1], [event])
        # Five bits do not suffice. The sixth rules out the other sensor.
        self.assertEqual(lab.experiment(2, 0, 0, 'joint', 'left', 4)['candidates'][4],
                         ['left','right'])

    def test_independent_trace(self):
        m = graph.joint()
        names = tuple(m.graph)
        ids = {v: i for i,v in enumerate(names)}
        ports = tuple(tuple(ids[u] for u in row) for row in m.graph.values())
        start = m.start(1, 2, 'right', 3)
        pulses = [(ids[u],ids[v]) for u,v in start]
        end = []
        chaos.simulate(ports, pulses, m.size*m.tick, True, state_out=end)
        actual = [(names[u], names[v]) for u,v in end]
        self.assertEqual(m.read(actual)['verdict'], dict(pair=(1,2), channel='right'))
        back = branch.turn_table(m.graph, reverse=True)
        self.assertEqual(branch.run(back, actual, m.size*m.tick, reverse=True)[0], start)

    def test_laws(self):
        for mixed in (False, True):
            altered = lab.experiment(2, 1, 1, 'mixed' if mixed else 'same', 'law')
            flipped = lab.experiment(2, 1, 1, 'mixed' if mixed else 'same', 'A0')
            self.assertEqual(altered['left'], flipped['left'])
            self.assertEqual(altered['right']==flipped['right'], not mixed)
            self.assertEqual(altered['candidates'][-1], ['law'] if mixed else ['A0','law'])
            self.assertEqual(flipped['candidates'][-1], ['A0'] if mixed else ['A0','law'])
            self.assertEqual(altered['diagnostic'], altered['candidates'][-1])
            self.assertEqual(flipped['diagnostic'], flipped['candidates'][-1])
        self.assertEqual(lab.experiment(2,2,0,'mixed','normal')['candidates'][-1], ['normal','law'])

    def test_reference_and_candidates(self):
        for n in range(2, 9):
            for a, b in [(1, 1), (0, 0), (2**n-1, 2**n-2)]:
                self.assertEqual(lab.predict(n, lab.reference(n, a, b)), (a,b))
        for mode, a, b in product(('same','mixed'), range(4), range(4)):
            for event in ('left','right','common','normal','law','A0','B1'):
                words = lab.observations(2, a, b, 22, mode, event, 2)
                rows = lab.diagnose(2, lab.reference(2, a, b), mode, *words)[0]
                self.assertIn(event, rows[-1])
                if event in ('left','right','common'):
                    self.assertEqual(rows[-1], [event])
        self.assertEqual(lab.experiment(8,0,77,'solo','A1')['candidates'][16], ['A1','left'])

    def test_records(self):
        for r in witness.records():
            n = r['bits']
            if n <= 4:
                self.assertEqual(witness.study(n), r)
            scale = 1 << (n-2)
            predicted = [[x*scale,y*scale,(x ^ (y%2))*scale,
                          (y ^ (1-y%2))*scale, 1+y%2] for x in (1,3) for y in range(4)]
            self.assertEqual(r['law_vs_state'], predicted)
            self.assertEqual(r['law_vs_normal'], [[a*scale,b*scale] for a,b in product((0,2), repeat=2)])
            for key, nth in [('first',1),('second',2)]:
                a,b,event = r['examples'][key]
                x,y = dict(witness.changes(n,a,b))[event]
                s = fib_sensor.observe(n,a,b,r[key])
                t = fib_sensor.observe(n,x,y,r[key])
                self.assertEqual(sum(u!=v for u,v in zip(s,t)), nth)
                self.assertNotEqual(s[-1],t[-1])

    def test_active_probe(self):
        for n in range(2, 9):
            q = 1 << (n-2)
            for a,b in product((0,2*q), repeat=2):
                normal, changed = [list(witness.stream(n,a,b,8,r)) for r in (False,True)]
                self.assertEqual(normal, changed)
                self.assertEqual((normal[5],normal[6]), (a,b))
                plus, minus = [list(witness.stream(n,a^q,b,7,r)) for r in (False,True)]
                self.assertEqual(plus[0], minus[0])
                self.assertNotEqual(plus[1]//(2*q), minus[1]//(2*q))
                self.assertEqual([i for i in range(1,7) if (plus[i]^minus[i]) & (2*q)], [1,2,3,4])
                for trace in (plus, minus):
                    for error in (0,1,2,3):
                        votes = sum((trace[i]//(2*q) ^ (i==error)) == plus[i]//(2*q)
                                    for i in range(1,4))
                        self.assertEqual(votes >= 2, trace is plus)
                for trace in (plus, minus):
                    self.assertEqual((trace[5]^q,trace[6]), (a,b))
                for t in range(1,6):
                    self.assertNotEqual((minus[t-1]^q,minus[t]), (normal[t-1],normal[t]))

    def test_unknown_time(self):
        for a,b in product(range(8), range(0,8,2)):
            instant = fib_sensor.observe(3,a^1,b,50)
            delayed = str(b>>2)+fib_sensor.observe(3,b,((a+b)%8)^1,49)
            self.assertEqual(instant,delayed)

    def test_validation(self):
        for args in [(1,0,0,'same','law'),(2,0,0,'solo','right'),(3,0,0,'joint','left'),
                     (2,1,1,'joint','law'),(2,4,0,'same','A0'),(2,1,1,'same','left',6)]:
            with self.assertRaises(ValueError):
                lab.experiment(*args)
