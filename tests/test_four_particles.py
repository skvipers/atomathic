from itertools import combinations
import unittest

from experiments.matter import formation_counts as fc
from experiments.matter import four_particles as four


class FourParticlesTest(unittest.TestCase):
    def test_formula(self):
        self.assertTrue(four.audit())
        data = fc.read()
        for mode, depth in fc.DEPTH.items():
            for n in range(1, depth+1):
                self.assertEqual(four.counts(n, mode == 'sparse'),
                                 fc.totals(data, mode, n, 4, True, None)[3:])
        self.assertEqual(four.crossover(), (30, 30))
        self.assertEqual(four.crossover(True), (31, 31))

    def test_transition(self):
        # A leading L escapes forever, a trailing R remains unpaired.
        for n in (28, 29, 30, 31, 32, 36, 47):
            curves = [[0]*6, [0]*6]
            for a, b in combinations(range(1, 2*n-1), 2):
                seed = '1'+'0'*(a-1)+'1'+'0'*(b-a-1)+'1'+'0'*(2*n-b-2)+'1'
                for i, success in enumerate(fc.result(seed)[2:]):
                    curves[0][i] += success
                    if '11' not in seed:
                        curves[1][i] += success
            for sparse in (False, True):
                self.assertEqual(four.counts(n, sparse), tuple(curves[int(sparse)]))
