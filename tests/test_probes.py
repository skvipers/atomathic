import json
import re
import unittest

from experiments.paths import ROOT

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace.probes import (
        BUDGETS, EVEN, ODD, changes, costs, coverage, environment, explore,
        groups, labels, listener, policy,
    )
    from experiments.workspace.repair import (
        JITTER, audit, certified, examples, extent, interval, mixed, study,
    )


@unittest.skipIf(np is None, "requires NumPy")
class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.series = list(groups())

    def test_budget(self):
        for method in (explore, mixed):
            seen = []
            def ask(x):
                x = np.asarray(x)
                seen.extend(x.reshape(-1, 2).tolist())
                return (x[..., 0] > 0).astype(int)
            points, answers = method(ask)
            np.testing.assert_array_equal(points, seen)
            self.assertEqual(len(set(map(tuple, seen))), 16)
            self.assertTrue((abs(points) < 1).all())
            np.testing.assert_array_equal(answers, points[:, 0] > 0)
        _, mode, rows = self.series[0]
        c = sum(coverage(r["final"][mode], np.array(r["founder"]["b"])[ODD], r["seed"])
                for r in rows)
        self.assertEqual(BUDGETS, (0, 4, 8, 16))
        np.testing.assert_array_equal(c[:, 0], [113, 148, 148, 151])
        self.assertAlmostEqual(c[-1, 1], 145.84765625)

    def test_hidden_region(self):
        d = examples()["306"]
        ask = listener(d)
        self.assertNotIn(6, explore(ask)[1])
        self.assertEqual(ask([.25, .25]), 6)
        for low, high in extent(d, 6):
            self.assertTrue(-.999 < low < high < .999)

    def test_policy(self):
        # Exact response 4 is expensive. The first strategy must keep it.
        guess = np.tile([4, 4], 21)
        library = np.array([4, 6])
        train = np.tile([10, 1], (3, 21, 1))
        self.assertTrue((policy(guess, library, train, True) == 4).all())
        self.assertTrue((policy(guess, library, train, False) == 6).all())
        row = self.series[-1][2][0]
        src = row["founder"]
        changed = np.array(src["b"])
        changed[ODD] = -1
        np.testing.assert_array_equal(labels(src), labels(dict(src, b=changed)))

    def test_adaptation(self):
        baseline = (28, 28, 25, 25, 15, 24)
        _, mode, rows = self.series[0]
        np.testing.assert_array_equal(sum(changes(r, mode) for r in rows), baseline)
        results = [study(r, m) for _, m, group in self.series for r in group]
        self.assertEqual(sum(r[0][2] for r in results), 83)
        summary = sum(r[1] for r in results)
        np.testing.assert_array_equal(summary[3], [8, 8, 76, 76])
        self.assertEqual(summary[0, 3], 0)

    def test_robust_shift(self):
        _, mode, rows = self.series[-1]
        self.assertEqual([r["seed"] for r in rows], list(range(400, 416)))
        dst = rows[11]["final"][mode]
        points, _ = mixed(listener(dst))
        low, high = interval(dst, 5, points, True)
        np.testing.assert_array_equal(audit(dst, 5, low, points, True), [0, 0, 1, 1])
        self.assertEqual(audit(dst, 5, high, points)[1], 4)
        below = listener(dst, (5, low - 64/2**24))
        self.assertFalse((below(points[:, None] + JITTER) == 5).all(axis=1).any())
        self.assertTrue(certified(dst, 5, low, [.999, -.4995]))
        self.assertFalse(certified(dst, 5, low, [1., 0.]))

    def test_costs_holdout(self):
        _, mode, rows = self.series[-1]
        stats = [costs(r, mode, environment()) for r in rows]
        self.assertEqual(sum(count for count, _ in stats), 38)
        for key, expected in (("volume", 5.332), ("all1", 21.961), ("all256", 4.495)):
            value = sum(m[key][1] for _, m in stats) * 60/(7 * 336)
            self.assertAlmostEqual(value, expected, places=3)

    def test_examples(self):
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        saved = json.loads(re.search('id="nrData">(.*?)</script>', html, re.S)[1])
        self.assertEqual(saved, examples())
