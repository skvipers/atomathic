import unittest

from experiments.observers import causal
from experiments.models.emergence import adjacency, distances


class CausalTests(unittest.TestCase):
    def test_orders_agree_on_space_and_metric(self):
        for size in causal.SIZES:
            base = causal.experiment(size)
            for order in causal.ORDERS:
                data = causal.experiment(size, order=order)
                self.assertEqual(data["edges"], base["edges"])
                self.assertEqual(data["best"], base["best"])
                self.assertEqual(data["best"], [t for x,t in data["cells"]])
                self.assertEqual(len(data["splits"]), (size-1)//2)
                if order == "queue":
                    self.assertEqual(data["depth"], data["best"])

    def test_no_barrier(self):
        data = causal.experiment()
        self.assertGreater(data["firstAfter"], 0)
        self.assertLess(data["firstAfter"], len(data["splits"]))
        self.assertGreater(data["corrections"], 0)
        self.assertGreater(data["detours"], 0)
        self.assertNotEqual(data["parent"], causal.experiment(seed=43)["parent"])
        self.assertEqual(data, causal.experiment())

    def test_pulse_ancestry(self):
        for topology in ("live","assembled","control"):
            for order in causal.ORDERS:
                data = causal.experiment(81, seed=10, order=order, topology=topology)
                graph = adjacency(81, data["edges"])
                self.assertEqual(distances(graph, 0), data["best"])
                self.assertEqual(sorted(data["arrivals"]), list(range(81)))
                self.assertEqual(data["splitsBeforeArrival"], sorted(data["splitsBeforeArrival"]))
                active = {0}
                for v in data["arrivals"][1:]:
                    p = data["parent"][v]
                    self.assertIn(p, active)
                    self.assertIn(p, graph[v])
                    self.assertEqual(data["depth"][v], data["depth"][p]+1)
                    self.assertGreaterEqual(data["depth"][v], data["best"][v])
                    active.add(v)

    def test_local_checks(self):
        edges = [(0,1),(1,2),(2,0)]
        self.assertTrue(causal.check_paths(edges,[0,1,1],[0,0,0]))
        self.assertFalse(causal.check_paths(edges,[0,1,2],[0,0,1]))
        self.assertFalse(causal.check_paths(edges,[0,1,1],[0,0,1]))
        self.assertFalse(causal.check_paths(edges,[0,1,0],[0,0,0]))

    def test_fixed_control(self):
        a = causal.experiment(243,17,topology="control")
        b = causal.experiment(243,18,topology="control")
        self.assertEqual(a["edges"], b["edges"])
        self.assertEqual(a["best"], b["best"])
        self.assertNotEqual(a["parent"], b["parent"])

    def test_limits(self):
        for args in ({"size":12},{"size":True},{"order":"unknown"},{"seed":-1},{"topology":"?"}):
            with self.assertRaises(ValueError):
                causal.experiment(**args)


class PhaseTests(unittest.TestCase):
    def test_examples(self):
        expected = [("111000000000","111000000000"),("100110000000","110110000000"),
                    ("111011100000","111011100000"),("100000011000","110101011000"),
                    ("111000001110","111000001110")]
        self.assertEqual(causal.compare("111",4), [list(pair) for pair in expected])
        for seed in ("111", "1"):
            for t, (a,b) in enumerate(causal.compare(seed,256)):
                self.assertEqual(a==b, t==0 or t%2==(seed=="1"))

    def test_even_observer(self):
        for word in range(256):
            for a,b in causal.compare(f"{word:08b}", 24):
                self.assertEqual(a[::2],b[::2])
        for seed in ("", "121", "1"*33):
            with self.assertRaises(ValueError):
                causal.compare(seed)
