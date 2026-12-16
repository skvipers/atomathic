import csv
import unittest
from itertools import product

from experiments.paths import DATA_DIR
from experiments.models.worlds import (MAPS, collision, copies, cycles, decode, encode, layer,
                    line, replication, rings, scaling)


class WorldTests(unittest.TestCase):
    def test_layers_against_literal_table(self):
        for code, width, offset in product(MAPS, (2, 4, 6), (0, 1)):
            apply = layer(code, width, offset)
            for state in range(1 << width):
                bits = list(decode(state, width))
                for i in range(offset, width, 2):
                    j = (i + 1) % width
                    digit = ("0" + code)[int(bits[i] + bits[j], 2)]
                    bits[i], bits[j] = f"{int(digit):02b}"
                self.assertEqual(apply(state), encode("".join(bits)))

    def test_padding_and_direction(self):
        frames = list(line("213-213", "1001", 10))
        self.assertEqual(frames[-1], (1 << 42) | (1 << 5))
        self.assertEqual(list(line("210-210", "1001", 1))[-1], 0)

    def test_cycles_with_transients(self):
        self.assertEqual(cycles([0, 2, 3, 2, 4, 1]), (1, 2, 2))
        self.assertEqual(cycles([0, 0, 1, 2]), (0, 1, 0))

    def test_ring_inventory(self):
        with (DATA_DIR / 'worlds.csv').open(encoding="utf-8") as file:
            data = list(csv.DictReader(file))
        self.assertEqual(len(data), 4096)
        for row, result in zip(data, rings(10), strict=True):
            code, fixed, period, start, reversible = result
            self.assertEqual((row["code"], int(row["nonzero_fixed"]), int(row["max_period"]),
                              row["cycle_seed"], bool(int(row["reversible"]))), result)
            self.assertEqual(reversible, all(set(k) == set("123") for k in code.split("-")))
            even, odd = (layer(k, 10, i) for i, k in enumerate(code.split("-")))
            state = encode(start)
            for t in range(1, period + 1):
                state = odd(even(state))
                self.assertEqual(state == encode(start), t == period)

    def test_two_growth_laws(self):
        self.assertEqual(scaling("030-110"), 3)
        self.assertEqual(scaling("230-230"), 4)
        self.assertIsNone(scaling("123-123"))

    def test_copy_filter(self):
        self.assertEqual(copies(encode("1110111"), "111"), [0, 4])
        for bits in ("111111", "01110111", "111011101"):
            self.assertEqual(copies(encode(bits), "111"), [])
        self.assertEqual(replication("032-133", "111"), ("2/6/14", 1))
        self.assertEqual(replication("033-130", "111"), ("2/6/14", 5))

    def test_binary_pattern(self):
        for code in ("033-130", "033-132"):
            for t, state in enumerate(line(code, "111", 2048)):
                if t % 2 == 0:
                    self.assertEqual(state.bit_count(), 3 * 2 ** (t // 2).bit_count())

    def test_collision(self):
        self.assertEqual(collision("210-210"), "1:1:-2")
        self.assertEqual(collision("213-213"), "1:1:0")
        self.assertEqual(collision("000-000"), "0:0:0")
        for x, y in ((12, 19), (25, 4), (23, 23)):
            state = list(line("210-210", "10"*x + "01"*y, 50))[-1]
            self.assertEqual(state.bit_count(), abs(x - y))
