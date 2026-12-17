from fractions import Fraction
from itertools import product
import unittest

from experiments.workspace.queue_bounds import LOW, bounds, clips, high_word, means, survival


class QueueBoundsTests(unittest.TestCase):
    def test_strict_record_identity(self):
        for bits in product((-1, 1), repeat=8):
            def wait(steps):
                w = 0
                for x in steps:
                    w = max(0, w + x)
                return w

            survives = all(sum(bits[:k]) > 0 for k in range(1, len(bits)+1))
            self.assertEqual(wait(bits) - wait(bits[1:]), int(survives))

    def test_every_horizon(self):
        for side, word in enumerate((LOW, high_word())):
            self.assertEqual(len(word), (16, 384)[side])
            self.assertEqual(len(clips(word)), 16)
            self.assertEqual(set(clips(word).values()), {len(word)//16})
            counts = survival(word)
            for k, value in enumerate(means(word), 1):
                self.assertEqual(Fraction(sum(counts[:k]), len(word)), value)
                self.assertEqual(value, bounds(k)[side])

    def test_seven_suffice(self):
        self.assertEqual(bounds(5)[0], Fraction(11, 8))
        self.assertEqual(bounds(6)[0], Fraction(23, 16))
        self.assertEqual(bounds(7)[0], Fraction(3, 2))
        self.assertEqual(bounds(), (Fraction(3, 2), Fraction(295, 16)))
