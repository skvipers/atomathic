import unittest

from experiments.models.evolution import simulate
from experiments.models.resonance import CODE, SEED, counts


def local(left, right):
    """Four output cells in the moving frame, using the original pair tables."""
    word = left[1:] + right[:3]
    for table in CODE.split("-"):
        out = ""
        for i in range(0, len(word), 2):
            number = int(("0" + table)[int(word[i:i+2], 3)])
            a, b = divmod(number, 3)
            out += f"{a}{b}"
        word = out[1:-1] if len(word) == 6 else out
    return word


class ResonanceTests(unittest.TestCase):
    def test_block_induction(self):
        even = ["2010", "2121", "1100", "1200"]
        odd = ["2010", "1101", "1112", "2111"]
        bits = ["0000", "1211"]
        t = 8
        row = list(simulate(CODE, SEED, t))[-1]
        start = 2*t + 2 + 1 - 2*t
        expected = "".join(even + [bits[i] for i in (1, 0, 1, 1)])
        self.assertEqual(row, bytes(start) + bytes(map(int, expected)) + bytes(3))
        for current, following in ((even, odd), (odd, even)):
            self.assertEqual([local(l, r) for l, r in zip(["0000"] + current, current)],
                             following)
        for i, left in enumerate(bits):
            for j, right in enumerate(bits):
                self.assertEqual(local(left, right), bits[i ^ j])
                self.assertEqual(local((even, odd)[i][-1], right), bits[i ^ j])

    def test_exact_counts(self):
        for t, row in enumerate(simulate(CODE, SEED, 4096)):
            self.assertEqual(counts(t), (row.count(1), row.count(2)), t)

    def test_solution_set(self):
        hits = {t for t in range(65537) if sum(counts(t)) == 2*t + 6}
        expected = {2**k+d for k in range(2, 17) for d in (0, 4) if 2**k+d <= 65536}
        self.assertEqual(hits, expected)

    def test_remote_ticks(self):
        for k in (3, 10, 100, 1000):
            t = 1 << k
            self.assertEqual(sum(counts(t)), 2*t + 6)
            self.assertEqual(sum(counts(t+4)), 2*t + 14)
            self.assertEqual(counts(t+8), (27, 11))
        with self.assertRaises(ValueError):
            counts(-1)
