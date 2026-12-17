from fractions import Fraction
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from experiments.logic import nested_mean as mean
from experiments.logic import nested_mean_check as check
from experiments.logic import nested_mean_density as density
from experiments.logic import nested_mean_sample as sample
from experiments.logic import nested_threshold as threshold


class DensityTests(unittest.TestCase):
    def test_graph_support_and_potential(self):
        states = density.initial()
        previous = Fraction(2)
        for row in density.layers(16):
            d = row.depth
            h = density.density(d, states)
            self.assertEqual(len(h), 1 << d)
            self.assertEqual(row.integral, Fraction(sum(h), 1 << d))
            self.assertEqual(row.potential, row.integral + Fraction(len(states), 1 << d))
            self.assertGreaterEqual(row.lost, 0)
            self.assertEqual(row.potential, previous - row.lost)
            if d >= 3:
                support = set(check.profile(d)) - {0}
                self.assertEqual(density.heights(states), support)
                top = max(support) // 2
                self.assertTrue(all(h[:top]))
                self.assertFalse(any(h[top:]))
            if d > 1:
                # A new interval can only arise from a flat piece at its base.
                for i, count in enumerate(h):
                    added = i % 2 == 0 and (0, i // 2) in old_states
                    self.assertLessEqual(count, old_h[i // 2] + added)
            old_states, old_h, previous = states, h, row.potential
            if d < 16:
                states = density.descend(states)
        self.assertEqual((row.states, row.flats, row.maximum), (24220, 1825, 14))
        with self.assertRaises(ValueError):
            list(density.layers(0))

    def test_grid_from_tent_series(self):
        for steps in range(10):
            size = 2 << steps
            for b in (steps + 1, 21, 100000):
                for shift in (-5, 0, 9):
                    points = {}
                    for i in range(size):
                        y = shift * size + b * i
                        for k in range(2, steps + 2):
                            y += min(i % (1 << k), (-i) % (1 << k))
                        slope = b + steps - 2 * (i // 2).bit_count()
                        points[y] = (slope, (y - (i % 2) * slope) // 2)
                    self.assertEqual(len(points), size)
                    self.assertEqual(density.leaf_grid(b, shift, steps), points)
            self.assertEqual(density.nonmerged(21, 21, 0, steps), 0)
            self.assertEqual(density.nonmerged(21, 25, 3, steps),
                             density.nonmerged(25, 21, -3, steps))
        self.assertGreater(density.nonmerged(21, 25, 3, 5), 0)
        with self.assertRaises(ValueError):
            density.leaf_grid(4, 0, 4)

    def test_two_parity_covers(self):
        states = density.initial()
        for d in range(1, 17):
            cover = (set(), set())
            for b, z in states:
                if b > 0:
                    cover[(d-b) % 2].update(range(z, z+b))
            right, other = density.parity_cover(d)
            self.assertEqual(cover[0], set(range(right)))
            self.assertEqual(len(cover[1]), other)
            self.assertTrue(cover[1].issubset(cover[0]))
            self.assertLess(Fraction(right+other, 1 << d), Fraction(10, 9))
            if d < 16:
                states = density.descend(states)
        self.assertEqual((right, other), (43690, 29124))
        for b in range(1, 41):
            cells = [density.internal_child(b, k, bit)
                     for k in range(b) for bit in (0, 1)]
            self.assertEqual(cells, [(a, k) for a in (b+1, b-1) for k in range(a)])
        for bit in (0, 1):
            self.assertEqual(density.internal_child(1, 0, bit),
                             density.internal_child(3, 2, bit))
        with self.assertRaises(ValueError):
            density.internal_child(0, 0, 1)

    def test_saved_design(self):
        results = sample.report()
        self.assertEqual(tuple(row.depth for row in results), sample.DEPTHS)
        self.assertEqual(sum(r.count for r in results), 10000000)
        for row in results[:4]:
            exact = mean.summary(row.depth)[1].average
            self.assertLessEqual(row.lower, exact)
            self.assertGreaterEqual(row.upper, exact)
        row = results[-2]
        self.assertEqual((row.depth, row.ordinary, row.crossing), (10000, 9669, 40464))
        self.assertAlmostEqual(float(row.estimate), 333.888897, places=5)
        self.assertAlmostEqual(float(row.lower), 313.018659, places=5)
        self.assertAlmostEqual(float(row.upper), 356.418243, places=5)
        for args in ((1, 0), (0, 0), (-1, 2), (3, 2), (True, 1)):
            with self.assertRaises(ValueError):
                sample.interval(*args)
        with self.assertRaises(ValueError):
            sample.estimate(3, 1000, 0, 100)

    @unittest.skipUnless(shutil.which("g++"), "requires G++")
    def test_sampler_support_and_every_crossing(self):
        Path("build").mkdir(exist_ok=True)
        with TemporaryDirectory(dir="build") as directory:
            exe = str(Path(directory).resolve() / "sampler.exe")
            subprocess.run(["g++", "-O2", "-std=c++17", "native/nested_mean_sample.cpp",
                            "-o", exe], check=True)
            for d in range(3, 16):
                w = check.profile(d)
                support = set(w) - {0}
                counts = threshold.fixed_costs(w)
                counts[(1 << d) - 1] += 1
                counts.extend([0] * (len(w) - len(counts)))
                text = subprocess.check_output([exe, str(d), "--check"], text=True)
                observed = [tuple(map(int, line.split())) for line in text.splitlines()]
                self.assertEqual(observed, [(t, int(t in support), c)
                                            for t, c in enumerate(counts)])
            trial = subprocess.check_output([exe, "6", "125000", "83700060"], text=True)
            self.assertEqual(trial.strip(), "6,125000,83700060,50817,83794")
