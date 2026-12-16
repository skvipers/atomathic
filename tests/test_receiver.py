import unittest

from experiments.signals.phase_sync import capture, matches, rotations
from experiments.signals.receiver import experiment, fixed_times, LIMITS


class ReceiverTest(unittest.TestCase):
    def test_known_paths(self):
        for m, phase, errors, plan, flips, count, end in (
            (3, 72, 0, 'continuous', [], 100, 100),
            (3, 92, 1, 'adaptive', [80], 78, 207),
            (4, 19, 2, 'adaptive', [99, 100], 107, 302),
        ):
            d = experiment(m, phase, errors, plan, flips)
            self.assertEqual((len(d['times']), d['times'][-1]+1), (count, end))
            self.assertEqual(d['flips'], flips)
            self.assertEqual(d['decoded'], m)
            self.assertEqual(d['remaining'][m-1], 1)
            rows = rotations()
            raw = capture('basic', m, phase, end)
            self.assertEqual(d['signal'], raw)
            self.assertEqual(d['record'], [int(raw[t]) ^ (t in flips) for t in d['times']])
            for k in (0, 7, 39, count-1, count):
                possible = set()
                for (n, theta, mask), bad in zip(rows, d['limits']):
                    cost = sum(d['record'][j] != ((mask >> (t % 101)) & 1)
                               for j, t in enumerate(d['times'][:k]))
                    self.assertEqual(sum(j <= k for j in bad), min(cost, errors+1))
                    if cost <= errors:
                        possible.add(n)
                if k == count:
                    self.assertEqual(possible, {m})
                elif k+1 == count:
                    self.assertGreater(len(possible), 1)
                    if errors == 0:
                        self.assertEqual(possible, {3, 5})

    def test_rotated_fixed_schedules(self):
        for e in range(3):
            times = fixed_times(e)
            self.assertEqual((len(times), times[-1]+1), LIMITS['fixed'][e])
            self.assertEqual(times, sorted(set(times)))
            readings = []
            for m, _, mask in rotations():
                bits = sum(1 << i for i, t in enumerate(times) if mask >> (t % 101) & 1)
                self.assertTrue(all((bits ^ x).bit_count() >= 2*e+1
                                    for n, x in readings if m != n))
                readings.append((m, bits))

    def test_plans_and_faults_on_skipped_steps(self):
        for plan, budgets in LIMITS.items():
            for e in range(len(budgets)):
                for m in (1, 3, 5):
                    d = experiment(m, 100, e, plan, list(range(e)))
                    self.assertEqual(d['decoded'], m)
                    if plan == 'continuous':
                        bits = ''.join(map(str, d['record']))
                        self.assertEqual(matches('basic', bits, e), [(m, 100, e)])
        self.assertEqual(experiment(errors=2, flips=[8])['flips'], [])
        for bad in [dict(m=False), dict(errors=True), dict(m=6), dict(phase=101), dict(plan=[]),
                    dict(plan='fast', errors=1), dict(flips=[1, 2]), dict(flips=[302]),
                    dict(flips=[False]), dict(flips=[1, 1], errors=2), dict(flips='1')]:
            with self.assertRaises(ValueError):
                experiment(**bad)


if __name__ == '__main__':
    unittest.main()
