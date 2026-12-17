import json
import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace.neuralese import (
        RESULT as ORIGINAL, compress, game, initialize, loss_grad,
    )
    from experiments.workspace.pricing import RESULT, PRICES, choose, paid, peak_bound, train


@unittest.skipIf(np is None, "requires NumPy")
class PricingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = game(38)
        cls.records = json.loads(RESULT.read_text(encoding="utf-8"))

    def test_price_derivative(self):
        net = initialize(4, 17)
        table = np.random.default_rng(16).uniform(.2, 1, (4, 8, 8))
        options = dict(log_reward=True, allowed=np.arange(8) < 5, price=.35)
        _, grads = loss_grad(net, table, **options)
        for w, g in zip(net, grads):
            for idx in np.ndindex(w.shape):
                value = w[idx]
                w[idx] = value + 1e-5
                plus = loss_grad(net, table, **options)[0]
                w[idx] = value - 1e-5
                minus = loss_grad(net, table, **options)[0]
                w[idx] = value
                self.assertAlmostEqual((plus - minus)/2e-5, g[idx], places=7)

    def test_replay_and_prices(self):
        original = next(row for row in json.loads(ORIGINAL.read_text(encoding="utf-8"))
                        if (row["limit"], row["width"], row["beta"]) == (38, 2, 7))
        self.assertEqual(train(self.t, 100), self.records[0])
        for record, pair in zip(self.records, original["pairs"], strict=True):
            for mode in ("soft", "joint", "frozen"):
                for row in record[mode]:
                    self.assertEqual(row["symbols"], len(set(row["b"])))
                    self.assertEqual(row["total"], self.t[np.arange(29), row["a"], row["b"]].sum())
                    self.assertEqual(row["changed"], sum(x != y for x, y in zip(pair["a"], row["a"])))
                    if mode == "frozen":
                        self.assertEqual(row["a"], pair["a"])
                    if "allowed" in row:
                        self.assertTrue(set(row["b"]) <= set(row["allowed"]))
            for p in PRICES:
                r = choose(record, "joint", p)
                self.assertEqual(paid(r, p), min(12552*60, 12496*60 + 203*p))
                self.assertGreater(choose(record, "soft", p)["symbols"], 2)
                if 0 < p <= 16:
                    self.assertEqual(set(r["b"]), {0, 4})
                    self.assertEqual(r["a"][-6:], [7]*6)
                    self.assertTrue(all(a != 7 for a in pair["a"][-6:]))
            self.assertGreater(min(record["frozen_floor"][:2]), 12496)

    def test_exact_risk(self):
        self.assertEqual([compress(self.t.min(axis=1), range(8), k)[0] for k in (1, 2, 3)],
                         [12552, 12496, 12496])
        self.assertEqual([peak_bound(self.t, k)[0] for k in (2, 3, 8)], [82, 81, 81])
        for table in self.t[-6:]:
            self.assertEqual([(a, b) for a in range(8) for b in (0, 4)
                              if table[a, b] == table.min()], [(7, 0)])
