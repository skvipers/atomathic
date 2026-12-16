from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.signals.length_probe import measure
from experiments.signals import noisy_sample as noisy
from experiments.signals.pair_return import QUINT


class NoisySampleTest(unittest.TestCase):
    def test_all_recordings(self):
        self.assertEqual(noisy.audit(), dict(records=22195, samples=78, duration=207))

    def test_independent_signal(self):
        # The receiver cannot see m, the unknown phase or the fault time.
        for m in range(1, 6):
            row = set(measure(m, QUINT*4)['response'])
            for start in range(101):
                for fault in (None, 0, 3, 10, 80, 104, 127, 180, 206):
                    seen = []
                    def bit(t):
                        seen.append(t)
                        return (t+start in row) ^ (t == fault)
                    n, times = noisy.read(bit)
                    self.assertEqual(seen, times)
                    self.assertEqual(n, m)
                    self.assertLessEqual(len(times), 78)
                    self.assertLess(times[-1], 207)
                    if (m, start, fault) == (3, 92, 80):
                        self.assertEqual((len(times), times[-1]), (78, 206))

    def test_chronological_orders(self):
        # Every legal placement of a fixed multiset must be tried.
        def schedules(prefix, stop):
            if not prefix:
                yield ()
            else:
                for head, t in noisy.last_choices(prefix, stop):
                    for first in schedules(head, t):
                        yield first+(t,)
        for residues in ((1, 3), (0, 1, 3), (0, 0, 1), (2, 2, 6, 6)):
            base = sorted(j+101*residues[:i].count(j) for i, j in enumerate(residues))
            moments = [t for t in range(206) if t%101 in residues]
            actual = sorted(schedules(base, 206))
            expect = [seq for seq in combinations(moments, len(base))
                      if sorted(t%101 for t in seq) == list(residues)]
            self.assertEqual(actual, expect)

    def test_reject_circular_program(self):
        with TemporaryDirectory() as root:
            file = Path(root)/'loop'
            file.write_text('0 1 6', 'ascii')
            with self.assertRaises(ArithmeticError):
                noisy.load(file)


if __name__ == '__main__':
    unittest.main()
