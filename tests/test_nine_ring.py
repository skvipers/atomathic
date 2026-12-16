"""Local XOR rules and dihedral width witnesses."""
from itertools import product
import unittest

from experiments.machines import nine_ring as nine
from experiments.machines import ring_width as rings


class NineRingTest(unittest.TestCase):
    def test_examples(self):
        full = nine.truth(nine.EXAMPLE)
        short = rings.polynomial(9, nine.LOCAL)
        self.assertEqual(nine.distribution(full), {60: 36, 61: 36, 62: 9, 63: 3})
        self.assertEqual(nine.distribution(short), {60: 48, 61: 36})
        self.assertEqual((nine.window(full), nine.window(short)), (9, 7))
        self.assertEqual({full[int(x,2)] for x in rings.orbit('001011011', True)},
                         {full[91]})

    def test_xor(self):
        self.assertEqual(nine.six_local(), (1024, (1, 2, 8, 8, 11, 11, 11), 8))
        self.assertEqual(nine.six_local(True), (512, (1, 2, 8, 8, 9, 9, 9), 9))
        self.assertEqual([nine.window(rings.example(n)) for n in range(5, 9)],
                         [4, None, 4, None])
        # Each repeated three-bit word has paired translations on a six-cycle.
        for block in product('01', repeat=3):
            word = int(''.join(block*2), 2)
            self.assertEqual((0x7a8d94a3c361995e >> word) & 1, 0)
        self.assertEqual(nine.window('1'*8), 0)
        self.assertIsNone(nine.window('1'*16))
        self.assertIsNone(nine.window('00000100'))
        with self.assertRaises(ValueError):
            nine.window('010')
        with self.assertRaises(ValueError):
            nine.truth([1, 1])
