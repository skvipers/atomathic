from itertools import product
import unittest

from experiments.matter import adder
from experiments.matter.mixed_chain import distinct, run
from experiments.matter.program_equivalence import compare, function_count, recover, shortest, signature


def programs(depth):
    return map(''.join, product('+*', repeat=depth))


def evaluate(s, word):
    for op in word:
        s = s+1 if op == '+' else 2*s
    return s


class EquivalenceTest(unittest.TestCase):
    def test_counts_and_shortest(self):
        # Independent oracle groups by results at inputs zero and one.
        first = {}
        for d in range(17):
            seen = set()
            for word in programs(d):
                pair = evaluate(0, word), evaluate(1, word)
                scale, bias = signature(word)
                self.assertEqual(pair, (bias, scale+bias))
                seen.add(pair)
                short = shortest(word)
                self.assertEqual(signature(short), (scale, bias))
                self.assertEqual(len(short), first.setdefault(pair, d))
                self.assertEqual(shortest(short), short)
                if len(short) == d:
                    self.assertEqual(word, short)
            self.assertEqual(len(seen), function_count(d))
            self.assertEqual(len({p[0] for p in seen}), distinct(d))

    def test_first_collisions(self):
        for d in range(6):
            by_sig = {}
            for word in programs(d):
                by_sig.setdefault(signature(word), set()).add(word)
            collisions = [g for g in by_sig.values() if len(g) > 1]
            self.assertEqual(collisions, [] if d < 5 else [{'+**++', '*+++*'}])
        self.assertEqual(shortest('*++'), '+*')
        self.assertEqual(shortest('+**++'), '+*+*')
        self.assertEqual(shortest('*+++*'), '+*+*')

    def test_timing(self):
        for d in range(7):
            streams = set()
            for word in programs(d):
                for bit in (0, 1):
                    result = run(bit, bit, bit, 1, word)
                    events = tuple(int(t) for r in result['rows'] for t in r['events'])
                    self.assertEqual(recover(d, events), word)
                    if bit == 0:
                        streams.add(events)
            self.assertEqual(len(streams), 2**d)

    def test_numeric_controls(self):
        for s in range(4):
            args = (min(1, s), int(s >= 2), int(s == 3), 1)
            for w in ('+**++', '*+++*', '+*+*'):
                data = run(*args, w)
                self.assertEqual(int(data['values'][-1]), 4*s+6)
            data = compare(*args, '++', '+*')
            self.assertFalse(data['equal'])
            self.assertEqual(data['left']['values'][-1] == data['right']['values'][-1], s == 0)

    def test_api(self):
        for w in ('-', '++ ', [], None, '*'*17):
            with self.assertRaises(ValueError):
                adder.experiment(mode='compare', other=w)
        args = dict(a=0, b=0, width=1, mode='compare', program='+**++', other='*+++*')
        data = adder.experiment(**args)
        self.assertTrue(data['equal'])
        self.assertEqual(data['left']['marks'], '00110')
        self.assertEqual(data['right']['marks'], '10001')
        self.assertEqual(data['left']['count'], '78376500')
        self.assertEqual(adder.experiment(**dict(args, other='+*+*'))['right']['count'], '4452307')
        mixed = adder.experiment(mode='mixed', program='+**++')
        self.assertEqual((mixed['functions'], mixed['shortest']), (31, '+*+*'))
