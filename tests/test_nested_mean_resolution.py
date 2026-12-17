from collections import Counter
from fractions import Fraction
from itertools import product
from math import sqrt
import unittest

from experiments.logic import nested_mean as mean
from experiments.logic import nested_mean_resolution as resolution
from experiments.logic import nested_threshold as threshold


class ResolutionTests(unittest.TestCase):
    def test_all_residues_from_direct_errors(self):
        for d in range(3, 11):
            n = 1 << d
            w = [height for height, _ in threshold.decoded(d)]
            prices = threshold.fixed_costs(w)
            for k in range(d+2):
                mod = 1 << k
                integers = Counter(t % mod for t in range(1, len(prices)))
                work = Counter()
                for t, price in enumerate(prices):
                    work[t % mod] += price
                positions = Counter(t % mod for t in w[1:])
                for r in range(mod):
                    row = resolution.mass(d, k, r)
                    self.assertEqual((row.integers, row.work, row.calibration),
                                     (integers[r], work[r], positions[r]))
                if k <= d:
                    work[(n-1) % mod] += 1
                    self.assertGreaterEqual(min(work.values())*mod,
                                            resolution.prefix_weight(d, k)*work.total())
                if k >= d:
                    self.assertIsNone(resolution.mass(d, d+1, 0).work_posterior)
        for args in ((5, -1, 0), (5, 7, 0), (5, 3, 8), (2, 1, 0)):
            with self.assertRaises(ValueError):
                resolution.mass(*args)

    def test_alternating_suffix(self):
        a = resolution.mass(40, 30, 715827882)
        b = resolution.mass(40, 30, 715827883)
        self.assertEqual((a.integers, a.work, a.calibration), (1365, 5739594, 2868278))
        self.assertEqual((b.integers, b.work, b.calibration), (1365, 5194, 65))
        self.assertAlmostEqual(float(a.work_posterior), .99822962)
        self.assertAlmostEqual(float(b.work_posterior), .33785882)
        self.assertEqual(resolution.reverse_witness(30, a.residue), 14)
        self.assertEqual(resolution.reverse_witness(30, b.residue), 0)
        self.assertEqual(resolution.mass(40, 41, 1282763565738).work, 524290)
        self.assertEqual(resolution.mass(40, 41, 1282763565739).work, 2)

    def test_reverse_witness_on_independent_words(self):
        for k in range(1, 13):
            sizes = [0]*(1 << k)
            for r in range(1, k):
                length = k-r-1
                for word in product((0, 1), repeat=length):
                    slope = 2*sum(word)-length
                    value = returns = 0
                    for bit in word:
                        returns += slope == 0
                        value = 2*value+(slope+1)*bit
                        slope += 1-2*bit
                    self.assertEqual(slope, 0)
                    for w in range(1, (1 << r)+1):
                        residue = ((value << (r+1))+w) % (1 << k)
                        sizes[residue] = max(sizes[residue], returns)
            self.assertEqual([resolution.reverse_witness(k, i) for i in range(1 << k)],
                             sizes)
            for h in range(1, k):
                self.assertLessEqual(sum(s >= h for s in sizes)*(1 << (h+1)), k*(1 << k))

    def test_limits_and_uniform_part(self):
        self.assertEqual(resolution.limit(0), (0., .5, 0.))
        self.assertEqual(resolution.limit(1), (1., 1., 1.))
        self.assertEqual(resolution.limit(.75)[:2], (.5, .75))
        for d in (40, 400, 4000):
            k = 3*d//4
            w = resolution.prefix_weight(d, k)
            self.assertAlmostEqual(float(w), sqrt(1-k/d), delta=2/d)
            self.assertEqual(resolution.prefix_weight(d, 1), Fraction(1))
        self.assertEqual(resolution.mass(200, 0, 0).work, mean.total(200))
        accuracy = resolution.small(20, 10)[1]
        self.assertAlmostEqual(float(accuracy), .5658296, places=6)
