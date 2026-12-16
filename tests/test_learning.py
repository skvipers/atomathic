from itertools import product
import json
import unittest

from experiments.observers import learning as l
from experiments.observers import researcher_check as batch


class LearningTests(unittest.TestCase):
    def test_graph(self):
        machine = l.Learner()
        stats = json.loads(l.DATA.read_text(encoding='utf-8'))
        self.assertEqual(len(machine.graph),stats['nodes'])
        self.assertEqual(stats['patterns'],2**l.ROUNDS)
        self.assertEqual(stats['reversed'],stats['cases'])
        rows = l.sequence([0]*3+[1]*10,1)
        initial = [machine.start(rows,explore) for explore in (False,True)]
        slots = batch.pack(initial)
        batch.advance(machine.forward,slots,l.SPAN)
        end = batch.unpack(slots,2)
        for q,p in zip(end,('greedy','learn')):
            self.assertEqual(machine.read(q),l.simulate(rows,p))
        self.assertEqual(''.join(str(x[0]) for x in machine.read(end[1])),'1110001000111')
        self.assertEqual(''.join(str(x[0]) for x in machine.read(end[0])),'111'+'0'*10)

    def test_independent_expectation(self):
        # Exhaust the independent personal errors. Complementing the relay
        # errors gives their exact conditional mean for the same decision path.
        rates = [.2]*4+[.8]*7
        for policy in l.POLICIES:
            total = 0.
            for bits in product(range(2),repeat=len(rates)):
                weight = 1.
                for p,b in zip(rates,bits):
                    weight *= p if b else 1-p
                for relay in (0,1):
                    rows = [((0,0),(relay,b)) for b in bits]
                    trace = l.simulate(rows,policy)
                    total += weight*.5*sum(t[5:7]!=list(row[1]) for row,t in zip(rows,trace))
            self.assertAlmostEqual(total,l.expected(rates,policy)[-1],places=9)

    def test_unseen(self):
        rows = l.sequence([.5]*64,23)
        for policy in ('learn','greedy'):
            trace = l.simulate(rows,policy)
            alternative = []
            for (claims,truth),t in zip(rows,trace):
                other = list(truth)
                other[1-t[0]] ^= 1
                alternative.append((claims,other))
            self.assertEqual(l.simulate(alternative,policy),trace)

    def test_lock_and_recovery(self):
        for state in product((0,1),repeat=3):
            for delay in range(4):
                t = 3+delay
                stable = [0]*t+[1]*20
                stable[:3]=state
                for bit in (0,1):
                    rows = [((0,0),(0,b)) for b in stable[:t]+[bit]*20]
                    trace = l.simulate(rows,'learn')
                    for i in range(t+8,len(trace)):
                        self.assertEqual(trace[i][0],int(bit or l.forced(i,True)))

    def test_api(self):
        data = l.experiment(10,90,64,128,1)
        self.assertAlmostEqual(data['runs']['learn']['mean'][-1],49.015,places=3)
        for policy in ('personal','relay'):
            self.assertAlmostEqual(data['runs'][policy]['mean'][-1],64)
        self.assertEqual(data,l.experiment(10,90,64,128,1))
        for args in [(101,),(-1,), (1,5,14), (0,100,3,2000), (False,)]:
            with self.assertRaises(ValueError):
                l.experiment(*args)

    def test_absorption(self):
        self.assertEqual(l.mean_until_lock(0),3)
        self.assertEqual(l.mean_until_lock(1),float('inf'))
        for p in (.2,.8,.9):
            # Each personal probe costs 0.5-p more than the relay baseline.
            n = 3000
            loss = l.expected([p]*n,'greedy')[-1]
            self.assertAlmostEqual((loss-n*p)/(.5-p),l.mean_until_lock(p),places=6)
