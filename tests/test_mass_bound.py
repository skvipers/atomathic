from itertools import product
import unittest

from experiments.matter.formation import classify
from experiments.matter import formation_counts as census
from experiments.matter.inverter import frames
from experiments.matter import mass_bound as bound
from experiments.matter.inverter import free_m


class MassTest(unittest.TestCase):
    def test_certificate(self):
        self.assertEqual(bound.audit(), dict(futures=12, states=154, edges=616))
        self.assertEqual(bound.rigidity_certificate(),
                         (58, ['10000', '10001', '10010', '10100']))
        self.assertTrue(bound.construction_certificate())

    def test_strict_bound(self):
        for bits in product('01', repeat=14):
            s = ''.join(bits)
            self.assertLessEqual(bound.products(s),
                                 s.count('1')-bound.directions(s).count('RL'), s)

    def test_write_and_read(self):
        for n in range(10):
            for b in map(''.join, product('01', repeat=n)):
                pad = (5*n+2*b.count('1')) % 6
                s = bound.write_bits(b, gap=n % 2, pad=pad)
                d = classify(s)
                v = d['molecules'][0][0]
                phases = [p for _, p in d['molecules']]
                self.assertEqual([x for x, _ in d['molecules']],
                                 [v+4*i for i in range(n+1)])
                self.assertFalse(d['units'] or d['escaped'])
                self.assertEqual(bound.read_phases(phases, pad), b)
                for step in (0, 1, 4):
                    shifted = [(p+step) % 6 for p in phases]
                    self.assertEqual(bound.read_phases(shifted), b[1:])
        for bad in ([], [1, 3], [0, 2, 2], [6]):
            with self.assertRaises(ValueError):
                bound.read_phases(bad)

    def test_shortest(self):
        for m in range(1, 12):
            for phase, sparse in product(range(6), (True, False)):
                seed = bound.shortest(m, phase, sparse)
                self.assertEqual(seed.count('1'), m+1)
                if sparse:
                    self.assertNotIn('11', seed)
                self.assertEqual([p for v, p in classify(seed)['molecules']], [phase]*m)
        # Check the minima against all unconstrained short binary starts.
        for n in range(1, 8):
            for s in map(''.join, product('01', repeat=2*n)):
                m = s.count('1')-1
                d = classify(s)['molecules']
                if m >= 1 and len(d) == m and len(set(p for v, p in d)) == 1:
                    self.assertLessEqual(len(bound.shortest(m, d[0][1], '11' not in s)),
                                         len(s))

    def test_triples(self):
        data = census.read()
        for mode, depth in census.DEPTH.items():
            for n in range(1, depth+1):
                self.assertEqual(bound.triple_count(n, mode == 'sparse'),
                                 census.totals(data, mode, n, 3)[-1])

    def test_optimal_seeds(self):
        for m in range(1, 41):
            for close in (True, False):
                s = bound.optimal_seed(m, close)
                self.assertEqual(s.count('1'), m+1)
                self.assertNotIn('11', s)
                d = classify(s)
                x = d['molecules'][0][0]
                self.assertFalse(d['escaped'] or d['units'])
                self.assertEqual(d['molecules'], [(x+4*i, 4) for i in range(m)])
                if m <= 10:
                    end = 20*m+40
                    expect = {}
                    for i in range(m):
                        expect.update(free_m(4, x+4*i, end, len(s)//2))
                    self.assertEqual(list(frames(s, end))[-1], expect)
        for m in (-1, 0, True):
            with self.assertRaises(ValueError):
                bound.optimal_seed(m)
