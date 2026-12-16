from itertools import product
import unittest

from experiments.matter import adder
from experiments.matter import mixed_chain as mix


def reference(value, ops):
    result = [value]
    for op in ops:
        value = value+1 if op == '+' else value*2
        result.append(value)
    return list(map(str, result))


class MixedChainTest(unittest.TestCase):
    def test_local_rule(self):
        self.assertEqual(mix.audit(), dict(clock=12, relay=12, gate=12, read=4, adder=10))
        for bad in ([1], [3, 3], [3, 1, 1]):
            with self.assertRaises(ArithmeticError):
                mix.decode(bad)

    def test_three_receivers(self):
        for a, b, cin in product(range(4), range(4), range(2)):
            for ops in product('+*', repeat=3):
                data = mix.run(a, b, cin, 2, ''.join(ops))
                self.assertEqual(data['values'], reference(a+b+cin, ops))

    def test_shortest(self):
        # Independent generation by appending either operation to all previous values.
        reachable = {0}
        for depth in range(17):
            self.assertEqual(len(reachable), mix.distinct(depth))
            for v in reachable:
                self.assertLessEqual(len(mix.program_for(v)), depth)
            for v in range(256):
                self.assertEqual(len(mix.program_for(v)) <= depth, v in reachable)
            reachable = {v+1 for v in reachable} | {v*2 for v in reachable}
        self.assertEqual(mix.program_for(13), '+*+**+')
        self.assertEqual(mix.program_for(0), '')

    def test_all_programs_from_zero(self):
        for depth in range(7):
            results = set()
            costs = set()
            for ops in product('+*', repeat=depth):
                data = mix.run(0, 0, 0, 1, ''.join(ops))
                self.assertEqual(data['values'], reference(0, ops))
                results.add(data['values'][-1])
                costs.add((data['count'], data['duration']))
            self.assertEqual(len(results), mix.distinct(depth))
            self.assertEqual(len(costs), 1)
        self.assertEqual(costs, {('1121309048', '3111664620')})

    def test_lab(self):
        for v in (0, 1, 13, 255):
            data = adder.experiment(0, 0, 0, 1, mode='mixed', target=v)
            self.assertEqual(data['values'][-1], str(v))
            self.assertEqual(data['program'], mix.program_for(v))
        for bad in (dict(program=None), dict(program='-'), dict(program='+'*17),
                    dict(target=True), dict(target=256), dict(cut=0)):
            with self.assertRaises(ValueError):
                adder.experiment(0, 0, 0, 1, mode='mixed', **bad)
        for ops in ('+'*16, '*'*16, '*+**++*+++*'):
            m = 2**32-1
            r = adder.experiment(m, m, 1, 32, mode='mixed', program=ops)
            self.assertEqual(r['values'], reference(2*m+1, ops))
