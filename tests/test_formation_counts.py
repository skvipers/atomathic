from collections import Counter
from fractions import Fraction as F
from itertools import product
from random import Random
import unittest

from experiments.matter import dilute
from experiments.matter import formation_counts as fc
from experiments.matter.formation import classify, split


class CensusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = fc.read()

    def test_denominators(self):
        for mode, depth in fc.DEPTH.items():
            a, b = 1, 2
            for n in range(1, depth+1):
                a, b = a+b, a+2*b
                self.assertEqual(fc.totals(self.data, mode, n)[0],
                                 4**n if mode == 'all' else a)
        self.assertEqual(fc.totals(self.data, 'all', 16),
                         (4294967296, 37235074, 166968805, 1696036))
        self.assertEqual(fc.totals(self.data, 'sparse', 22),
                         (1836311903, 36910289, 65102862, 1558679))
        self.assertEqual(fc.totals(self.data, 'sparse', 16, edges=True),
                         (2178309, 70867, 111692, 3754))

    def test_every_short_row(self):
        def spaced(n):
            if n == 0:
                yield ''
            elif n > 0:
                for rest in spaced(n-1):
                    yield '0'+rest
                if n == 1:
                    yield '1'
                for rest in spaced(n-2):
                    yield '10'+rest

        for mode, depth in [('all', 8), ('sparse', 10)]:
            for n in range(1, depth+1):
                counts = Counter()
                words = (spaced(2*n) if mode == 'sparse' else
                         map(''.join, product('01', repeat=2*n)))
                for word in words:
                    k = word.count('1')
                    edge = word[:2] != '00' and word[-2:] != '00'
                    for i, t in enumerate((1, *fc.result(word))):
                        counts[k, edge, i] += t
                for k, edge in product(range(2*n+1), (False, True)):
                    self.assertEqual(tuple(counts[k, edge, i] for i in range(9)),
                                     fc.totals(self.data, mode, n, k, edge, None))

    def test_limits(self):
        self.assertEqual(list(dilute.probabilities(5)), [
            (0, 0, 0), (0, 0, 0), (F(1, 4), 0, 0), (F(1, 16), 0, 0),
            (F(1, 32), F(19, 288), F(1, 3456)),
            (F(191, 6912), F(29, 864), F(1, 13824))])

    def test_clusters_against_single_sweep(self):
        # Widely separated particles. Compare every surviving free group,
        # its internal spacing and phase, even when there are more than two.
        rng = Random(355)
        for k in range(1, 10):
            for _ in range(100):
                residues = [rng.randrange(12) for _ in range(k)]
                stack = ()
                cells = ['0']*(120*k)
                for j, r in enumerate(residues):
                    cells[120*j+r] = '1'
                    if stack is not None:
                        stack = dilute.propagate(stack, r)
                seed = ''.join(cells)
                d = classify(seed)
                self.assertEqual(bool(d['escaped']), stack is None)
                if stack is None:
                    continue
                groups = []
                sites = [(v, p) for v, p in d['molecules']]+[(v, -1) for v in d['units']]
                for pos, phase in sorted(sites):
                    if not groups or pos-prev > 30:
                        groups.append([])
                        start = pos
                    groups[-1].append((pos-start, phase))
                    prev = pos
                expected = []
                for word in stack:
                    m, units = split(word)
                    expected.append(sorted(m+[(v, -1) for v in units]))
                self.assertEqual(groups, expected)
                self.assertEqual(fc.result(seed)[:3], dilute.labels(stack))

    def test_fixed_edges(self):
        fixed = list(dilute.edge_probabilities(9))
        self.assertEqual(fixed[:2], [None, None])
        self.assertEqual(fixed[4][2:], (0, 0, 0, 0, 0, F(1, 576)))
        self.assertEqual(fixed[7][2], F(1, 110592))
        for a, b in zip(list(dilute.probabilities(9))[2:], fixed[2:]):
            self.assertEqual(a[:2], b[:2])
            self.assertEqual(a[2], sum(b[2:])/6)
