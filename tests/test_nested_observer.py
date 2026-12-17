from collections import Counter
from fractions import Fraction
from itertools import combinations, product
import unittest

from experiments.logic import nested_observer as obs, nested_tape as nt


def words(depth):
    return [w for w in product((0,1), repeat=nt.period(depth)) if sum(w)%2]


def risk(shallow, deep, times):
    def law(rows):
        return Counter(tuple(w[t%len(w)] for t in times) for w in rows)
    a, b = law(shallow), law(deep)
    return sum(min(Fraction(count,len(shallow)),Fraction(b[key],len(deep))) for key,count in a.items())/2


class DepthTests(unittest.TestCase):
    def test_inverse(self):
        for d in (1,2):
            self.assertEqual(obs.exhaustive(d),2**(nt.period(d)-1))
        for bad in [(), (1,0), (1,0,0,1), (0,0,0,2), (1,0,1,1,0,0)]:
            with self.assertRaises(ValueError):
                obs.from_word(bad)

    def test_all_starts(self):
        counts = Counter()
        for b in range(16):
            for regs in product(range(4),repeat=3):
                tree = nt.two_level(b,regs,feedback=True)
                counts[tuple(obs.observe(tree,8))] += 1
        self.assertEqual(counts,Counter({w:8 for w in words(2)}))

    def test_critical_time(self):
        for depth in range(1,9):
            n = 2*nt.period(depth)
            a = tuple(obs.observe(nt.Nested(2,depth,feedback=True),n))
            b = tuple(obs.observe(nt.Nested(2,depth+1,feedback=True),n))
            self.assertEqual(a[:-1],b[:-1])
            self.assertNotEqual(a[-1],b[-1])
            self.assertEqual(a,tuple(obs.zero_direction(depth,t) for t in range(n)))
            self.assertTrue(obs.compatible(depth,enumerate(b[:-1])))
            self.assertFalse(obs.compatible(depth,enumerate(b)))
        t = 2**101-1
        self.assertEqual((obs.zero_direction(99,t),obs.zero_direction(100,t)),(1,0))
        self.assertFalse(obs.compatible(100,[(0,1),(t+1,0)]))
        self.assertTrue(obs.compatible(101,[(0,1),(t+1,0)]))

    def test_decisions(self):
        s,b = words(1),words(2)
        for k in range(9):
            for sparse in (False,True):
                e = obs.error_exponent(1,k,sparse)
                expected = Fraction(1,2**e) if e is not None else 0
                times = tuple(obs.best_schedule(1,k)) if sparse else range(k)
                self.assertEqual(risk(s,b,times),expected)
                if sparse:
                    self.assertEqual(min(risk(s,b,t) for t in combinations(range(8),k)),expected)
        self.assertEqual(obs.error_exponent(99,18,True),10)
        self.assertEqual(obs.error_exponent(99,18),1)
        self.assertEqual(obs.error_exponent(99,2**100+8),10)
        self.assertIsNone(obs.error_exponent(99,2**101))
