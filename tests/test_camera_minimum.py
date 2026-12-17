import importlib.util
import unittest
from itertools import product

from experiments.observers import camera_minimum as cm
from experiments.observers import ring_cameras as rc


class MinimumTests(unittest.TestCase):
    def test_charges_avoid_exclusive_interval(self):
        # All choices of nonadjacent interior centers and nonempty intervals.
        for horizon in range(3, 15):
            for mask in range(1 << (horizon - 2)):
                if mask & (mask << 1):
                    continue
                centers = [i + 2 for i in range(horizon - 2) if mask & (1 << i)]
                for first in range(1, horizon + 1):
                    for last in range(first, horizon + 1):
                        if any(first <= t <= last for t in centers):
                            continue
                        pairs = cm.charge_pairs(first, last, centers)
                        ticks = {t for pair in pairs for t in pair}
                        self.assertEqual(len(ticks), 2 * len(centers))
                        self.assertTrue(all(1 <= t <= horizon for t in ticks))
                        self.assertTrue(ticks.isdisjoint(range(first, last + 1)))

    def test_speed_bound(self):
        self.assertEqual(cm.lower_bound(45), 36)
        self.assertEqual(cm.lower_bound(31), 25)  # ceil(7m/9) wins here

    def test_witnesses(self):
        routes = cm.saved_routes()
        self.assertEqual(list(routes), list(range(3, 34, 2)))
        self.assertEqual([len(r) for r in routes.values()],
                         [4, 6, 8, 8, 10, 12, 14, 15, 17, 19, 21, 22, 24, 26, 27, 29])
        for m, route in routes.items():
            with self.subTest(m=m):
                self.assertLessEqual(cm.lower_bound(m), len(route))
                self.assertEqual(cm.replay(m, route), 2 * m * m)
                self.assertEqual(len(rc.histories(rc.patterns(m), route)), 2 * m * m)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            cm.replay(5, [(0, 0), (2, 0)])
        with self.assertRaises(ValueError):
            cm.replay(5, [(0, 0)] * 8)
        with self.assertRaises(ValueError):
            cm.lower_bound(6)

    def test_factorization(self):
        # Exhaust all four-tick walks at m=3 up to rotation. Either cycle
        # can distinguish both signs, hence the translation by one.
        m = 3
        words = list(rc.patterns(m))
        masks = []
        for readings in cm.distinctions(m, 4):
            masks.append(sum(1 << (6 * t + i % 6) for t, i in readings))
        for d in range(6):
            for steps in product((-1, 0, 1), repeat=6):
                path = [(0, d)]
                for a, b in zip(steps[::2], steps[1::2]):
                    x, y = path[-1]
                    path.append((x + a, y + b))
                direct = len(rc.histories(words, path)) == len(words)
                reduced = False
                for shift in (0, 1):
                    bits = 0
                    for t, pair in enumerate(path, 1):
                        for i in pair:
                            bits |= 1 << (6 * t + (i + shift) % 6)
                    reduced |= all(bits & mask for mask in masks)
                self.assertEqual(direct, reduced)

    @unittest.skipUnless(importlib.util.find_spec("pysat"), "optional python-sat")
    def test_search(self):
        for m, expected in ((3, 4), (5, 6), (7, 8), (9, 8), (11, 10)):
            with self.subTest(m=m):
                self.assertIsNone(cm.solve(m, expected - 1))
                self.assertEqual(len(cm.optimum(m)), expected)
