from itertools import combinations_with_replacement
from random import Random
import unittest

from experiments.logic import nested_depth_blocks as blocks
from experiments.logic import nested_depth_symmetric as sym
from experiments.logic import nested_observer as observer


class SymmetricCutTests(unittest.TestCase):
    def test_bounds_and_all_small_weights(self):
        for h in range(2, 102, 2):
            self.assertEqual(sym.price(h), blocks.two_blocks(h, h - 1)[0])
            self.assertEqual(sym.price(h), blocks.bounds(h, h - 1)[0])
        self.assertEqual(sym.price(40), 21)
        for h in range(2, 12, 2):
            k = 1 << h
            for w in range(1, k):
                if w == k // 2:
                    continue
                d = h - 1 - blocks.order(w)
                self.assertEqual(blocks.general_recover(h, h - 1, (w, w), "two"), d)
                self.assertEqual(blocks.general_recover(h, h - 1, (w, w + 1), "two"), h)

    def test_all_gap_multisets_at_eight(self):
        a = 8
        cases = 0
        for c in range(1, a + 1):
            for gaps in combinations_with_replacement(range(1, a + 1), c):
                (u, m), (v, n) = sym.groups(a, c, gaps)
                for total, mask in ((u, m), (v, n)):
                    self.assertLess(mask, 1 << c)
                    self.assertEqual(total, sum(x for i, x in enumerate(gaps) if mask >> i & 1))
                delta = v - u
                self.assertGreater(delta, 0)
                self.assertEqual(delta % c, 0)
                if c & (c - 1) == 0:
                    self.assertNotEqual(delta % (a * a // 2), 0)
                slack = a * c - sum(gaps)
                for base in (0, slack, 2 * slack):
                    w = sym.target(a, c, base, u, delta)
                    self.assertTrue(0 <= w - base - 2*u <= 4*a*a - 2*a*c)
                    v2 = w + 2 * delta
                    for y in (w, v2):
                        self.assertEqual(y % (2 * c), 0)
                        self.assertTrue(2*a <= y <= 4*a*a - 2*a)
                        self.assertNotEqual(y, 2*a*a)
                    self.assertNotEqual(blocks.order(w), blocks.order(v2))
                cases += 1
        self.assertEqual(cases, 12869)

    def test_raw_clocked_witnesses(self):
        rng = Random(819)
        for h in (8, 10, 12):
            k, w = 1 << h, 1 << (h // 2)
            for mod in range(1, w + 1):
                def step(state, t, bit):
                    if t <= k:
                        return (state + bit) % mod
                    if mod % 4 == 2:
                        return (state + bit) % (2 * (1 + t // w % (w // 2)))
                    if mod % 4 == 0:
                        return (state + bit) % (w - 2)
                    return (state + t * bit) % w
                records = sym.witness(h, step)
                self.assertEqual(len({sym.run(step, r) for r in records}), 1)
                self.assertEqual(len({sym.label(h, r) for r in records}), 2)
                if h == 8:
                    for data in records:
                        d = sym.label(h, data)
                        # Build a true tree from a period and replay two blocks.
                        p = 2 << d
                        count = sum(data) // (2*k // p)
                        if d == h:
                            halves = [list(data[:k]), list(data[k:])]
                            for half in halves:
                                rng.shuffle(half)
                            period = halves[0] + halves[1]
                        else:
                            period = [1] * count + [0] * (p - count)
                            rng.shuffle(period)
                        tree = observer.from_word(period)
                        raw = bytes(observer.observe(tree, 2*k))
                        for t in (0, k):
                            self.assertEqual(sorted(raw[t:t+k]), sorted(data[t:t+k]))
            # Noncommuting, time-varying transitions in the second block.
            for c in (1, w // 2 - 1, w // 2):
                table = [rng.choices(range(w), k=2*w) for _ in range(k)]
                def step(state, t, bit):
                    if t <= k:
                        return (state + bit) % (2*c)
                    return table[t-k-1][2*state + bit]
                a, b = sym.witness(h, step)
                self.assertEqual(sym.run(step, a), sym.run(step, b))
                self.assertNotEqual(sym.label(h, a), sym.label(h, b))

    def test_exclusions(self):
        for h in (0, 5, None):
            with self.assertRaises(ValueError):
                sym.price(h)
        with self.assertRaises(ValueError):
            sym.witness(40, None)
        with self.assertRaises(ValueError):
            sym.witness(8, lambda state, t, bit: state + bit)
        for word in (bytes(512), bytes([1])*512, bytes([0, 1])*256,
                     bytes([1, 1]) + bytes(510), bytes(511)):
            with self.assertRaises(ValueError):
                sym.label(8, word)


if __name__ == "__main__":
    unittest.main()
