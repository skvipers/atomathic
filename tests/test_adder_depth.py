from itertools import product
import unittest

from experiments.matter import adder
from experiments.matter import adder_depth as chain
from experiments.matter import increment


class DepthTest(unittest.TestCase):
    def test_certificate(self):
        self.assertEqual(chain.audit(), dict(relays=36, additions=12))
        self.assertEqual(chain.sizes(3, 2), dict(blocks=5, support=107, clocks=1849,
                                                count=9302, period=5334))
        for d in range(1, 21):
            p = chain.sizes(3, d)
            self.assertLessEqual(7*(12**d-1)//11, p['support'])
            self.assertLessEqual(p['support'], 7*(19**d-1)//18)

    def test_clearance(self):
        marks = chain.schedule(2)[2]
        words = [chain.digit(a, b) for a, b in product(range(2), repeat=2)]
        signals = [chain.source_signal(w, 2) for w in words+[chain.FLUSH, '']]
        for j, (codes, limit) in enumerate(zip((chain.PHASE, chain.phases(0), chain.phases(2)),
                                               (1490, 97, 13))):
            self.assertEqual(max(chain.transmit(s, w)[3] for s in codes for w in signals), limit)
            time, fixed = marks[j]
            signals = [chain.wire(5334, tuple(sorted(fixed+(time,)*x))) for x in range(2)]

    def test_all_short_triples(self):
        for n in range(1, 5):
            for a, b, cin in product(range(2**n), range(2**n), (0, 1)):
                first = a+b+cin
                baseline = None
                for p in (0, 1):
                    middle = None
                    for q in (0, 1):
                        data, events, links = chain.run(a, b, cin, n, (p, q))
                        self.assertEqual(data['values'], [first, first+p, first+p+q])
                        self.assertEqual(len(events), 1865*n+3707)
                        self.assertEqual(links[-1], [5334*i+3305 for i in range(n+2)
                                                    if ((first+p+q) >> i) & 1])
                        if baseline is None:
                            baseline = events, links[0]
                        if middle is None:
                            middle = links[1]
                        self.assertEqual(baseline, (events, links[0]))
                        self.assertEqual(middle, links[1])

    def test_multiple_receivers(self):
        for d in (1, 3):
            for switches in product(range(2), repeat=d):
                data = chain.run(1, 1, 1, 1, switches)[0]
                self.assertEqual(data['values'], [3+sum(switches[:i]) for i in range(d+1)])
                if d == 1:
                    self.assertEqual(data['count'], increment.run(1, 1, 1, 1)[0]['count'])

    def test_lab(self):
        for p, q in product((False, True), repeat=2):
            data = adder.experiment(2**32-1, 2**32-1, 1, 32, mode='triple', plus=p, third=q)
            self.assertEqual(data['value'], 2**33-1+p+q)
            self.assertEqual(len(data['binary']), 34)
        for args in (dict(third=1), dict(width=33), dict(cut=0)):
            with self.assertRaises(ValueError):
                adder.experiment(mode='triple', **args)
