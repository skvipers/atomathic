import math
import unittest
from collections import Counter
from itertools import product

from experiments.machines import vanishing as v
from experiments.matter.inverter import frames


class VanishingTests(unittest.TestCase):
    def test_horizontal_tape(self):
        for n in range(13):
            histogram = Counter()
            weights = Counter()
            for word in map("".join, product("01", repeat=n)):
                first = next((h for h, row in enumerate(frames(word, 8)) if not row), None)
                histogram[first] += 1
                if first in (0, 2):
                    weights[word.count("1")] += 1
            self.assertEqual([histogram[h] for h in range(9)],
                             [v.first_empty(n, h) for h in range(9)])
            self.assertEqual(weights, {3*k: math.comb(n//2-k, k) for k in range(n//4+1)})

    def test_puzzle(self):
        solutions = []
        for word in map("".join, product("01", repeat=8)):
            rows = list(frames(word, 4))
            if rows[3] and not rows[4]:
                solutions.append(word)
        self.assertEqual(solutions, ["10000101"])
        self.assertEqual(v.by_deadline(8, 4), 8)
        self.assertEqual(v.first_empty(100, 4), v.first_empty(101, 4))

    def test_first_returns(self):
        for h, size in enumerate([1, 2, 3, 4, 7, 18, 106], start=1):
            self.assertEqual(sum(v.blocks(h).values()), size)
        self.assertEqual(v.blocks(6), {1:1, 2:1, 3:1, 4:1, 5:4, 6:5, 7:1, 8:2, 10:2})
        self.assertIsNone(v.blocks(8))

    def test_repeatable_section(self):
        zero = (0,) * 7
        def walk(s, word):
            for i in range(0, len(word), 2):
                s = v.advance(s, word[i:i+2])
                self.assertIsNotNone(s)
                self.assertNotEqual(s, zero)
            return s
        start = walk(zero, "1001")
        loop = "10011110111100"
        self.assertEqual(walk(start, loop), start)
        self.assertEqual(v.advance(start, "01"), zero)
        for k in (1, 2, 10, 101):
            word = "1001" + loop*k + "01"
            rows = list(frames(word, 8))
            self.assertTrue(rows[7])
            self.assertFalse(rows[8])
            self.assertTrue(all(list(frames(word[:i], 8))[-1] for i in range(2, len(word), 2)))

    def test_two_loops(self):
        self.assertEqual([len(v.graph(h)) for h in range(1, 9)], [1, 2, 4, 6, 11, 23, 54, 126])
        zero = (0,) * 7
        states = {"A": (0, 2, 0, 0, 0, 0, 0), "B": (0, 1, 2, 1, 0, 0, 0)}

        def walk(s, bits):
            for i in range(0, len(bits), 2):
                s = v.advance(s, bits[i:i+2])
                self.assertIsNotNone(s)
                if i < len(bits)-2:
                    self.assertNotIn(s, [zero, *states.values()])
            return s

        self.assertEqual(walk(zero, "1111111000"), states["B"])
        self.assertEqual(walk(states["B"], "00010001"), zero)
        for (src, dst), word in v.ROUTES.items():
            self.assertEqual(walk(states[src], word), states[dst])
        for k in range(5):
            word = "1111111000" + v.ROUTES["BB"]*k + "00010001"
            self.check_first_return(word)

    def check_first_return(self, word):
        rows = list(frames(word, 8))
        self.assertTrue(rows[7])
        self.assertFalse(rows[8])
        self.assertTrue(all(list(frames(word[:i], 8))[-1] for i in range(2, len(word), 2)))

    def test_equal_weight_blocks(self):
        for k in range(1, 8):
            words = set()
            for route in map("".join, product("AB", repeat=k-1)):
                word = v.braided_block(route)
                j = route.count("B")
                self.assertEqual((len(word), word.count("1")), (6+14*k+4*j, 3+9*k+3*j))
                words.add(word)
                if k <= 5:
                    self.check_first_return(word)
            self.assertEqual(len(words), 2**(k-1))
