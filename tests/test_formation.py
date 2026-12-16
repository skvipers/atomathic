from itertools import product
import unittest

from experiments.matter import formation as f
from experiments.matter.inverter import free_m


class FormationTest(unittest.TestCase):
    def test_slow_binary_family(self):
        for k in range(25):
            seed = f.slow_seed(k)
            d = f.classify(seed)
            self.assertNotIn('11', seed)
            self.assertEqual(d['state'], '0201'+'0001'*k)
            self.assertEqual(d['wait'], 9*(k+1))
            self.assertEqual(len(d['molecules']), k+2)
            self.assertFalse(d['escaped'] or d['units'])
            self.assertEqual(f.energy(d['state']), k+2)

    def test_every_starter(self):
        for v, p in product(range(6), repeat=2):
            x, y = f.starter(v, p)
            self.assertIn(y-x, range(3, 14, 2))
            seed = '1'+'0'*(y-x-1)+'1'
            row = list(f.frames(seed, 12))[-1]
            self.assertEqual({i+x: c for i, c in row.items()}, free_m(p, v, 12))

    def test_certificate(self):
        self.assertEqual(f.audit(), dict(histories=238, prefixes=27, steps=9))
        for k in range(25):
            word = '2010'+'0010'*k
            self.assertEqual(f.energy(word), k+2)
            self.assertEqual(f.settle(word)[0], 9*(k+1))

    def test_horizontal_tape(self):
        for seed in map(''.join, product('012', repeat=6)):
            n = len(seed)//2
            d = f.classify(seed)
            self.assertLessEqual(d['wait'], 9*f.energy(d['state']))
            end = n+d['wait']+len(d['free'])+32
            row = {end-2*v: 1 for v in d['units']}
            row.update({2*u+1-end: 1 for u in d['escaped']})
            for v, phase in d['molecules']:
                row.update(free_m(phase, v, end, n))
            self.assertEqual(list(f.frames(seed, end))[-1], row, seed)

    def test_census(self):
        all_rows, sparse = f.census()
        for d, counts in [(all_rows, (262144, 25242, 107757, 129145, 11773, 22, 5)),
                          (sparse, (6765, 3413, 2191, 1161, 633, 18, 4))]:
            self.assertEqual(tuple(d[k] for k in
                ('total','none','one','many','clean','maxWait','maxM')), counts)

    def test_protocol(self):
        for x in range(256):
            a, b = [f.probe(seed, x, 8) for seed in f.SEEDS]
            self.assertEqual(a['inputs'], b['inputs'])
            self.assertEqual((a['value'], b['value']), (2*x, x+1))

    def test_all_signals_at_start(self):
        for seed in f.SEEDS:
            for x, width in [(0, 3), (5, 3), (7, 3), (255, 8)]:
                p = f.probe(seed, x, width)
                initial = list(seed.ljust(2*p['epoch'], '0'))
                for u in p['inputs']:
                    initial[2*u+1] = '1'
                end = p['epoch']+len(p['final'])+32
                expected = free_m(0, len(p['final'])-len(seed)//2, end, p['epoch'])
                expected.update({2*u+1-end: 1 for u in p['outputs']})
                for row in f.frames(''.join(initial), end):
                    pass
                self.assertEqual(row, expected)

    def test_experiment(self):
        for seed, result in zip(f.SEEDS, [10, 6]):
            d = f.experiment(seed)
            self.assertEqual(d['probe']['value'], result)
            self.assertEqual(d['rows'][0][-d['left']:18-d['left']], seed)
        self.assertIsNone(f.experiment('0'*18)['probe'])
        for args in [('0',), ('2'*18,), (None,), (f.SEEDS[0], 8), (f.SEEDS[0], True)]:
            with self.assertRaises(ValueError):
                f.experiment(*args)
