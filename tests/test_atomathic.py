import unittest
from itertools import product

from atomathic import Frame, simulate
from experiments.models.explore import fit, observe, predict


class AtomathicTests(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(list(simulate("aaAAA")), [
            Frame("aaAAA"), Frame("aAaAA", 1), Frame("AaAaA", 2),
            Frame("AAaAa", 2), Frame("AAAaa", 1),
        ])

    def test_synchronous(self):
        self.assertEqual(list(simulate("aAB", emit=True)), [
            Frame("aAB"), Frame("AabB", 1, "b"),
            Frame("AaBbc", 1, "c"), Frame("ABabc", 1),
        ])
        self.assertEqual(list(simulate("aAbB", emit=True))[1], Frame("AabBbc", 2, "bc"))

    def test_boundaries(self):
        for state in ("", "AAA", "aa", "AAAaa"):
            self.assertEqual(list(simulate(state, emit=True)), [Frame(state)])
        self.assertEqual(list(simulate("zZ", emit=True))[-1], Frame("Zz", 1))
        with self.assertRaises(ValueError):
            list(simulate("a1"))
        with self.assertRaises(ValueError):
            list(simulate("aA", emit=True, limit=2))

    def test_arbitrary_order_without_births(self):
        for word in product("aA", repeat=8):
            frames = list(simulate("".join(word)))
            pairs = sum(word[:i].count("a") for i, x in enumerate(word) if x == "A")
            self.assertEqual(sum(f.exchanges for f in frames), pairs)
            self.assertEqual(frames[-1].state, "".join(sorted(word)))

    def test_cascade(self):
        for x, y, z in product(range(5), repeat=3):
            obs = observe("a"*x + "A"*y + "B"*z, True)
            self.assertEqual(obs["b"], x*y)
            self.assertEqual(obs["c"], x*y*z)
            if x and y and z:
                self.assertEqual(obs["такты"], x*y*z + x + y + z - 1)

    def test_order_and_duration(self):
        for length in range(1, 7):
            for gates in product("ABC", repeat=length):
                # Independent sequential count of ordered subsequences.
                counts = dict(a=2, b=0, c=0, d=0)
                for gate in gates:
                    before = sum(counts.values())
                    counts[{"A": "b", "B": "c", "C": "d"}[gate]] += counts[gate.lower()]
                frames = list(simulate("aa" + "".join(gates), emit=True))
                self.assertEqual(len(frames) - 1, length - 1 + before)
                for species, number in counts.items():
                    self.assertEqual(frames[-1].state.count(species), number)

    def test_interpolation(self):
        data = {(x,): observe("a" + "AB"*x, True)["c"] for x in (1, 2, 3)}
        model = fit(data)
        self.assertEqual(predict(model, (12,)), observe("a" + "AB"*12, True)["c"])
