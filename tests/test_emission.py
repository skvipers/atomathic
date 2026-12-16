from fractions import Fraction
from itertools import product
import unittest

from experiments.matter import emission as e
from experiments.matter.formation import classify
from experiments.matter.inverter import free_m


class EmissionTest(unittest.TestCase):
    def test_exact_cost(self):
        (c, a, phases), (s, _, _) = e.census()
        self.assertEqual((c['total'], c['two'], c['strict'], c['strictHits']),
                         (262144, 31547, 1638, 20))
        self.assertEqual((c['inside'], c['insideHits'], c['expected']),
                         (44, 1, Fraction(26, 21)))
        self.assertEqual((sum(a.values()), sum(phases.values()), c['joint']),
                         (50, 11773, 94386))
        self.assertEqual((s['total'], s['strict'], s['strictHits'], s['joint']),
                         (6765, 19, 0, 0))
        self.assertLessEqual(c['maxWait'], 22)

    def test_pruning(self):
        actual = set(e.candidates(6))
        expected = set()
        for i in range(4**6):
            w = f'{i:012b}'
            d = classify(w)
            times = tuple(d['escaped'])
            if (len(times)==2 and len(d['molecules'])==1 and not d['units']
                    and e.vacant(w, times)):
                expected.add((w, times, d['molecules'][0]))
        self.assertEqual(actual, expected)
        self.assertEqual(sum(1 for _ in e.candidates(9, True)), 19)
        self.assertFalse(list(e.pairs(8)))
        self.assertEqual(sorted(r[0] for r in e.pairs(9)), [4, 6, 8])

    def test_delay_law(self):
        self.assertEqual(e.audit()['cases'], 36)
        for t in range(20):
            for gap in range(1, 25):
                out, m, units = e.receive((t, t+gap))
                fired = bool(out and len(m)==1 and not units)
                self.assertEqual(fired, t%6 == 4 and gap%6 == 4)
                if fired:
                    self.assertEqual((out, m), ((t+gap+1,), ((1, 2),)))
        for bits in product(range(2), repeat=5):
            times = tuple(16*i+t for i, b in enumerate(bits)
                          for t in ((7, 9), (10, 14))[b])
            events = tuple(16*i+15 for i, b in enumerate(bits) if b)
            self.assertEqual(e.receive(times), (events, ((5, -80 % 6),), ()))

    def test_whole_tapes(self):
        for kind, choices in e.SOURCES.items():
            w0, w1 = choices
            self.assertEqual([w0[i::2].count('1') for i in range(2)],
                             [w1[i::2].count('1') for i in range(2)])
            if kind in ('spaced', 'single'):
                self.assertNotIn('11', w0+'0'+w1)
            for bit, w in enumerate(choices):
                base = classify(w)
                times = tuple(base['escaped'])
                self.assertTrue(e.vacant(w, times))
                self.assertEqual(e.packet(times), bool(bit))
                if kind in ('single', 'move'):
                    self.assertTrue(e.vacant(choices[1-bit], times))
                    self.assertEqual(sum(a!=b for a, b in zip(w0,w1)), 2)
                for phase, bypass in product(range(6), (False, True)):
                    d = e.experiment(kind, bit, phase, bypass)
                    out, ms, units = (times, (), ()) if bypass else e.receive(times, phase)
                    self.assertEqual(tuple(d['pulses']), times)
                    self.assertEqual(tuple(d['output']), out)
                    v, p = base['molecules'][0]
                    self.assertEqual(d['molecules'], [(v, (p-len(w)//2)%6)]
                                     +[(e.DISTANCE+x, q) for x,q in ms])
                    self.assertEqual(d['units'], [e.DISTANCE+x for x in units])
                    h = len(d['rows'])-1
                    expected = {2*u+1-h:1 for u in out}
                    expected.update({h-2*v:1 for v in d['units']})
                    for v,p in d['molecules']:
                        expected.update(free_m(p, v, h))
                    self.assertEqual(dict(d['rows'][-1]), expected)
            zero, one = [e.experiment(kind, b) for b in (0, 1)]
            self.assertEqual(one['molecules'], zero['molecules'])
            self.assertEqual(len(one['output']), 1)
            self.assertEqual(zero['output'], [])
            self.assertEqual(set(one['rows'][-1]) ^ set(zero['rows'][-1]),
                             {(2*one['output'][0]+1-60, 1)})

    def test_invalid_args(self):
        for opt in [dict(kind=''), dict(kind=[]), dict(phase=-1), dict(phase=6),
                    dict(bit=True), dict(bit=2), dict(bypass=0)]:
            with self.assertRaises(ValueError):
                e.experiment(**opt)
