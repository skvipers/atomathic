from itertools import combinations
from random import Random
import unittest

from experiments.signals.length_probe import measure
from experiments.signals.pair_return import QUINT
from experiments.signals import two_errors as receiver


class DoubleFaultTest(unittest.TestCase):
    def test_exact_cost_and_duration(self):
        self.assertEqual(receiver.verify(), dict(ambiguous=[3867, 55591],
                                                 samples=107, duration=302))

    def test_chronological_physical_reading(self):
        random = Random(429)
        for m in range(1, 6):
            physical = set(measure(m, QUINT*4)['response'])
            for phase in range(101):
                for errors in ((), (13,), (99, 100), (38, 39),
                               random.sample(range(302), 2)):
                    seen = []

                    def sample(t):
                        seen.append(t)
                        return ((t+phase) in physical) ^ (t in errors)

                    answer, times = receiver.read(sample)
                    self.assertEqual(answer, m)
                    self.assertEqual(times, seen)
                    self.assertEqual(times, sorted(set(times)))
                    self.assertNotIn(8, times)
                    self.assertEqual(39 in times,
                                     any(((t+phase) in physical) ^ (t in errors)
                                         for t in (13, 38)))
                    self.assertLessEqual(len(times), 107)
                    self.assertLess(times[-1], 302)
                    if (m, phase, errors) == (4, 19, (99, 100)):
                        self.assertEqual(times[99:], [102, 103, 152, 155, 156, 200, 201, 301])

    def test_two_balls_independently(self):
        # Exhaustive short signals, including coincident projections and gaps.
        for mask in (7, 19, 63):
            words = [x for x in range(64) if x & mask == x]
            for a, b in combinations(words, 2):
                expected = {x for x in words
                            if (x ^ a).bit_count() <= 2 and (x ^ b).bit_count() <= 2}
                actual = set(receiver.common(a | 128, b, mask))
                self.assertEqual(actual, expected)
            self.assertEqual(set(receiver.common(0, 0, mask)),
                             {x for x in words if x.bit_count() <= 2})

    def test_reject_inconsistent_recording(self):
        with self.assertRaises(ArithmeticError):
            receiver.read(lambda t: 1)


if __name__ == '__main__':
    unittest.main()
