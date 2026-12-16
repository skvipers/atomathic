import json
import unittest
from itertools import product

from experiments.logic import branch
from experiments.observers import inheritance as h
from experiments.observers import inheritance_check as check
from experiments.observers import witness


class InheritanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.machine = h.Inheritance()

    @classmethod
    def tearDownClass(cls):
        del cls.machine

    def test_graph(self):
        for v,row in self.machine.graph.items():
            self.assertEqual(len(row),len(set(row)))
            self.assertTrue(all(v in self.machine.graph[u] for u in row))
        self.assertEqual(len(h.fresh_book()),308)

    def test_exhaustive(self):
        actual = check.check(self.machine)
        data = json.loads(h.DATA.read_text(encoding='utf-8'))
        self.assertEqual(json.loads(json.dumps(actual)),data)
        self.assertEqual(actual['reversed'],16*2*2*2*3*55)
        self.assertEqual(sum(row['stale'] for row in actual['groups']),440)
        for row in actual['groups']:
            if row['audit'] or row['damage'] or not row['change']:
                self.assertEqual(row['stale'],0)
            if row['damage']:
                self.assertEqual(row['detected'],0)

    def test_uninterrupted(self):
        m = self.machine
        for args in [(0,2,True,True,True,None,29),(1,3,False,True,False,0,42),
                     (0,0,False,True,False,None,None)]:
            q = start = m.start(*args)
            whole = branch.run(m.forward,start,h.SPAN)[0]
            q = list(q)
            for _ in range(h.STEPS):
                h.advance(m.forward,q)
            self.assertEqual(whole,q)
            self.assertEqual(m.pair(q),args[:2])
            _,regs,s = check.reference(*args[:6])
            self.assertEqual(m.state(q,h.STEPS),regs)
            i = args[-1]
            if i is not None:
                s=s[:i]+str(1-int(s[i]))+s[i+1:]
            self.assertEqual(m.read(q),s)

    def test_triangle(self):
        for x,y in product((0,2),repeat=2):
            cycle = [(x,y+1),(x+1,y+1),(x+1,y)]
            for p,q in zip(cycle,cycle[1:]+cycle[:1]):
                self.assertEqual(witness.signals(2,*p,6)[0],witness.signals(2,*q,6,True)[0])
        self.assertEqual([check.distances(i) for i in (3,4,9,10)],[(1,0),(1,1),(3,2),(3,3)])

    def test_damaged_and_stale(self):
        m = self.machine
        # A lost old answer can leave both past laws possible even after an audit.
        for minus,change,damage in [(False,True,0),(True,False,1)]:
            q = m.start(0,0,minus,change,False,damage)
            for i in range(1,37):
                h.advance(m.forward,q)
                if i==18:
                    self.assertEqual(m.state(q,i)[2],'0000')
                if i==28:
                    self.assertEqual(m.state(q,i)[4],'1')
            self.assertEqual(m.state(q,36)[5],'0101')
            self.assertEqual(m.state(q,36)[1],'01' if minus else '10')

    def test_validation(self):
        for args in [(4,0,False,True,True),(0,0,1,True,True),(0,0,True,True,True,2),
                     (0,0,True,True,False,None,54),(1,3,False,True,False,None,-1)]:
            with self.assertRaises(ValueError):
                self.machine.start(*args)
