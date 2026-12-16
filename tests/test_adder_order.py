from itertools import product
import unittest

from experiments.matter import adder
from experiments.matter import adder_order as order
from experiments.matter.check_order import step
from experiments.matter.m_link import RULE


class OrderTest(unittest.TestCase):
    def test_certificate(self):
        self.assertEqual(order.audit(), 60)
        self.assertEqual(order.PERIOD, 13782)
        for word, c in ((None, 964), ('prefix', 2151), ('', 4876), (order.FLUSH, 4885)):
            self.assertEqual(len(order.input_times(word)), c)
        with self.assertRaises(ArithmeticError):
            order.decode((order.BIT_TIME,))

    def test_horizontal_rule(self):
        for a, b in product(range(3), repeat=2):
            x, y = RULE[3*a+b]
            out = step(int(a == 1), int(a == 2), int(b == 1), int(b == 2))
            self.assertEqual(out, (int(y == 1), int(y == 2), 2*int(x == 1), 2*int(x == 2)))

    def test_swap(self):
        for n in range(1, 6):
            for a, b, c in product(range(2**n), range(2**n), (0, 1)):
                for p, q in product((False, True), repeat=2):
                    data = adder.experiment(a, b, c, n, mode='order', plus=p, third=q)
                    s = a+b+c
                    t = s+1 if p else 2*s
                    self.assertEqual(data['values'], [s, t, t+1 if q else 2*t])
                    self.assertEqual(data['count'], 4892*n+12876)
                    self.assertEqual(len(data['binary']), n+4-p-q)

    def test_streams(self):
        streams = {}
        for p, q in product((False, True), repeat=2):
            data, events, links = order.run(3, 2, 0, 3, p, q, capture=True)
            streams[p, q] = (events, *links)
            self.assertEqual(len(events), data['count'])
            self.assertEqual(len(links[2]), len(data['binary'])+data['binary'].count('1'))
        for p, q in streams:
            self.assertEqual(streams[p, q][:2], streams[0, 0][:2])
            self.assertEqual(streams[p, q][2], streams[p, 0][2])
            self.assertNotEqual(streams[p, q][3], streams[p, not q][3])

    def test_lab(self):
        for p, q in product((False, True), repeat=2):
            data = adder.experiment(2**32-1, 2**32-1, 1, 32, mode='order', plus=p, third=q)
            t = 2**33 if p else 2*(2**33-1)
            self.assertEqual(data['value'], t+1 if q else 2*t)
        for args in (dict(third=0), dict(plus=1), dict(width=33), dict(cut=0)):
            with self.assertRaises(ValueError):
                adder.experiment(mode='order', **args)
