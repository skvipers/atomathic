from itertools import combinations
import unittest

from experiments.signals import adaptive_sample as adaptive
from experiments.matter.formation import classify
from experiments.signals.length_probe import horizontal, measure
from experiments.matter.m_counter import A
from experiments.signals import phase_sync as sync
from experiments.signals import sample_code as sc


class PhaseSyncTest(unittest.TestCase):
    def test_physical_replies(self):
        for name, word in sync.QUERIES.items():
            responses, period = sync.sources(name)
            for m, response in enumerate(responses, 1):
                seed, epoch = horizontal(m, capacity=5, word=word*3)
                actual = classify(seed)
                self.assertEqual(len(actual['molecules']), m)
                self.assertEqual(actual['units'], [])
                self.assertEqual([t-epoch for t in actual['escaped']],
                                 [i*period+t for i in range(3) for t in response])
                for s in (0, 1, 13, period-1):
                    signal = sync.capture(name, m, s, 2*period)
                    self.assertEqual(signal, sc.readout(actual['escaped'],
                                                        range(epoch+s, epoch+s+2*period)))

    def test_distances(self):
        self.assertTrue(sync.audit())
        for name, sizes in {'basic': [100, 101, 201, 202],
                            'single': [142, 143, 285, 286],
                            'marked': [132, 155, 275, 310],
                            'double': [132, 144, 166, 167]}.items():
            for d, length in enumerate(sizes, 1):
                self.assertEqual(sync.window(name, d)[0], length)
        self.assertEqual(sync.window('marked', 3, phase=False)[0], 154)
        for t in range(10):
            for phase in (False, True):
                self.assertEqual(sync.window('basic', 2*t+1, phase)[0], 101*t+100)
        self.assertEqual(sync.capture('basic', 3, 72, 99),
                         sync.capture('basic', 5, 72, 99))

    def test_minimum_noncontiguous_sets(self):
        for d in (1, 2, 3, 4, 5):
            for phase in (False, True):
                plan = sync.fixed_plan(d, phase)
                q, r = divmod(d, 2)
                self.assertEqual(len(plan), 101*q+r*(100 if phase else (80 if q else 81)))
                self.assertEqual(plan, tuple(sorted(set(plan))))
                # Count the actual differences remaining across all rotations.
                masks = [0]*(q+r)
                for t in plan:
                    masks[t//101] |= 1 << (t%101)
                worst = min(sum((m & (x ^ y)).bit_count() for m in masks)
                            for (a, _, x), (b, _, y) in combinations(sync.rotations(), 2)
                            if phase or a != b)
                self.assertEqual(worst, d)

    def test_correct_during_an_unaligned_window(self):
        for name, size in (('basic', 201), ('double', 166)):
            for m in range(1, 6):
                for phase in (0, 12, size-1):
                    original = sync.capture(name, m, phase, size)
                    for i in (0, size//2, size-1):
                        signal = original[:i]+str(1-int(original[i]))+original[i+1:]
                        self.assertEqual(sync.matches(name, signal, 1),
                                         [(m, phase%len(sync.QUERIES[name]), 1)])
        self.assertEqual(len(sync.matches('basic', '')), 505)
        with self.assertRaises(ValueError):
            sync.matches('basic', '0102')
        with self.assertRaises(ValueError):
            sync.capture('basic', 6, 12, 100)

    def test_adaptive_fast_and_slow(self):
        self.assertTrue(adaptive.verify())
        # The physical stream comes from the same queries regardless of
        # any decisions about when to sample it.
        for m in range(1, 6):
            row = set(measure(m, sync.QUINT*3)['response'])
            for start in range(101):
                for fast, cost, horizon in ((False, 43, 175), (True, 63, 100)):
                    actual = []
                    def bit(t):
                        actual.append(t)
                        return t+start in row
                    outcome, times = adaptive.read(bit, fast=fast)
                    self.assertEqual(times, actual)
                    self.assertEqual(outcome, m)
                    self.assertLessEqual(len(times), cost)
                    self.assertLess(times[-1], horizon)

    def test_eight_sample_solution(self):
        self.assertEqual(sc.one_pass(), ('00011000', '11001000', '00000110',
                                         '01100000', '00000001'))
        for m, word in enumerate(sc.one_pass(), 1):
            for i in range(len(word)):
                signal = word[:i]+str(1-int(word[i]))+word[i+1:]
                self.assertEqual(sc.nearest(signal, sc.one_pass(), 3), m)
            trial = measure(m, sc.PROTECTED, capture=True)
            self.assertEqual(trial['rows'][-1], '0'*14+A*m)
        # There is no intervening return of all five trains to their
        # original phases with a common shift.
        trials = [measure(i, sc.PROTECTED, capture=True) for i in range(1, 6)]
        for t in range(1, len(sc.PROTECTED)):
            strings = [a['rows'][t] for a in trials]
            self.assertFalse(all(s.lstrip('0') == A*m for m, s in enumerate(strings, 1)))


if __name__ == '__main__':
    unittest.main()
