from itertools import combinations, combinations_with_replacement
import unittest

from experiments.matter.formation import classify
from experiments.signals.length_probe import horizontal, measure
from experiments.signals.pair_return import FIVE_DRIFT, FIVE_MIXED, QUAD, QUAD_BITS, QUINT
from experiments.signals import sample_code as sc


def corrupt(bits, positions):
    return ''.join(str(int(b) ^ int(i in positions)) for i, b in enumerate(bits))


class SampleReadTest(unittest.TestCase):
    def test_exact_costs(self):
        self.assertTrue(sc.audit())
        for size, w, samples in ((4, QUAD, (5, 26, 29)),
                                 (4, QUAD_BITS, (17, 60)),
                                 (5, FIVE_MIXED, (6, 33, 36, 75)),
                                 (5, FIVE_DRIFT, (33, 63, 97, 108)),
                                 (5, QUINT, (17, 66, 70))):
            histories = [measure(i, w)['response'] for i in range(1, size+1)]
            self.assertEqual(sc.fewest(histories), samples)
            self.assertEqual(len(set(min(h, default=None) for h in histories)), size)
        self.assertIsNone(sc.fewest([(1, 2), (1, 2)]))
        self.assertIsNone(sc.fewest([(1,), (), (3,)], 2))

    def test_actual_horizontal_replies(self):
        for d in range(1, 7):
            times = sc.plan(d)
            table = sc.code(d)
            self.assertEqual(len(times), 3*d)
            self.assertEqual(sc.separation(table), d)
            for n, bits in enumerate(table, 1):
                seed, epoch = horizontal(n, capacity=5, word=QUINT*((d+1)//2))
                result = classify(seed)
                events = [t-epoch for t in result['escaped']]
                self.assertEqual(sc.readout(events, times), bits)
                self.assertEqual(len(result['molecules']), n)
                self.assertFalse(result['units'])

    def test_shortest_code_and_motion(self):
        self.assertEqual(sc.compact(), ('010001', '110010', '000111', '100100', '001000'))
        self.assertEqual(sc.six_samples(sc.fused()), sc.SHORTEST)
        for word, times, table in ((sc.FUSED, sc.SHORTEST, sc.compact()),
                                   (sc.PROTECTED, sc.EIGHT, sc.one_pass())):
            for n, bits in enumerate(table, 1):
                seed, epoch = horizontal(n, capacity=5, word=word)
                result = classify(seed)
                events = [t-epoch for t in result['escaped']]
                self.assertEqual(sc.readout(events, times), bits)
                self.assertEqual(len(result['molecules']), n)
                self.assertFalse(result['units'])
                for i in range(len(bits)):
                    self.assertEqual(sc.nearest(corrupt(bits, [i]), table, 3), n)

    def test_all_six_column_layouts(self):
        # Independent enumeration permits repeated columns. Constant
        # columns can be deleted and would yield a forbidden length-5 code.
        edges = list(combinations(range(1, 6), 2))
        cuts = edges+[(i,) for i in range(1, 6)]
        masks = {cut: tuple(int((i in cut) != (j in cut)) for i, j in edges)
                 for cut in cuts}
        good = []
        for six in combinations_with_replacement(cuts, 6):
            if all(sum(row) >= 3 for row in zip(*(masks[c] for c in six))):
                good.append(frozenset(six))
        self.assertEqual(len(good), 105)
        self.assertTrue(all(len(item) == 6 for item in good))
        self.assertEqual(set(good), sc.layouts())
        self.assertEqual(sum(all(len(c) == 2 for c in item) for item in good), 75)
        with self.assertRaises(ValueError):
            sc.six_samples([(), ()])

    def test_detection_and_correction(self):
        for d in range(1, 8):
            for m, record in enumerate(sc.code(d), 1):
                for errors in range((d-1)//2+1):
                    for positions in combinations(range(len(record)), errors):
                        self.assertEqual(sc.decode(corrupt(record, positions), d), m)
        for bits in sc.code(2):
            for i in range(6):
                self.assertIsNone(sc.decode(corrupt(bits, [i]), 2))
        # Two flips can turn the reading of 5 into a plausible damaged 3.
        self.assertEqual(sc.decode(corrupt(sc.code(3)[4], [4, 5]), 3), 3)
        for d in (0, -1, True, 2.5):
            with self.assertRaises(ValueError):
                sc.plan(d)
        for row in ('02', None, '01', '00x'):
            with self.assertRaises(ValueError):
                sc.decode(row)


if __name__ == '__main__':
    unittest.main()
