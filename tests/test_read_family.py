from itertools import product
from random import Random
import unittest

from experiments.matter.formation import classify, prepare, settle
from experiments.signals import length_probe as lp
from experiments.signals import length_search as search
from experiments.signals.probe_design import record_design
from experiments.signals import read_family as rf


class InfiniteFamilyTest(unittest.TestCase):
    def check_run(self, family, m):
        sample = lp.measure(m, family.word, family.marker)
        expected = rf.Products.from_row(sample['final'], sample['end'])
        record = family.result(m)
        self.assertEqual(list(record.response), sample['response'])
        self.assertEqual(record.molecules, len(expected.molecules))
        self.assertEqual(record.units, len(expected.units))
        self.assertEqual(family.products(m), expected)

    def test_quiet_and_wave(self):
        for n in range(7):
            for digits in product('01', repeat=n):
                f = rf.derive(''.join(digits))
                for m in range(1, f.start+6):
                    self.check_run(f, m)
        for word, start in ((lp.PROBE, 4), (lp.FEWER, 3), (lp.LIGHT, 3),
                            (lp.FAST, 6), (lp.FIRST, 1), ('00011', 1)):
            f = rf.derive(word)
            self.assertEqual((f.start, f.period), (start, 3))
            for m in range(1, f.start+10):
                self.check_run(f, m)

    def test_arbitrary_boundaries(self):
        rng = Random(445)
        for i in range(72):
            w = ''.join(rng.choices('01', k=rng.randrange(1, 100)))
            marker = ''.join(rng.choices('012', k=rng.randrange(14))) if i % 2 else ''
            f = rf.derive(w, marker=marker)
            for m in (1, max(1, f.start-1), f.start, f.start+1, f.start+2, f.start+12):
                self.check_run(f, m)
            if not marker:
                for first in (False, True):
                    ok = f.verdict('first' if first else 'last')[0] == 'unique'
                    self.assertEqual(ok, search.separates(w, first))
        for word in ('2', False, [1]):
            with self.assertRaises(ValueError):
                rf.derive(word)
        for n in (False, -2, 0, '5'):
            with self.assertRaises(ValueError):
                f.result(n)

    def test_causal_limit(self):
        f = rf.derive(rf.SILENT)
        self.assertEqual(f.verdict('full'), ('unique', ()))
        self.assertEqual(f.verdict(), ('limit', (2,)))
        self.assertEqual(f.verdict('first'), ('missing', (2,)))
        self.assertIsNone(f.known_after(2))
        self.assertEqual(f.result(2).response, ())
        for t in (0, 100, 10**6, 10**80):
            small, rays = f.candidates(t, ())
            self.assertIn(2, small)
            self.assertEqual(len(rays), 3)
            for start, step in rays:
                self.assertGreaterEqual(f.result(start).response[0], t)
                if start-step >= f.start:
                    self.assertLess(f.result(start-step).response[0], t)
        self.assertEqual(rf.derive('00011').verdict(), ('same', (1, 4)))

    def test_earliest_decision(self):
        for word in (lp.PROBE, lp.FAST, lp.LIGHT, lp.FEWER, lp.FIRST, rf.SILENT,
                     '00011', '1', '01101110000010000010000101000010000010100101111100011'):
            f = rf.derive(word)
            for m in [*range(1, 14), 10**40]:
                trace = f.result(m).response
                k = f.known_after(m)
                def candidates(t):
                    return f.candidates(t, [x for x in trace if x < t])
                if k is None:
                    self.assertNotEqual(candidates(10**43), ([m], []))
                else:
                    self.assertGreater(k, 0)
                    self.assertNotEqual(candidates(k-1), ([m], []))
                    self.assertEqual(candidates(k), ([m], []))
        for args in ((-1, []), (1, [1]), (2, [1, 1]), (5, [3, 0])):
            with self.assertRaises(ValueError):
                f.candidates(*args)

    def test_shortest_record_census(self):
        sets = record_design()
        self.assertEqual({k:len(v) for k,v in sets.items()},
                         {(17,'limit'):10, (18,'same'):46, (18,'limit'):33, (18,'unique'):2})
        self.assertIn((rf.SILENT, (2,)), sets[17, 'limit'])
        self.assertEqual([w for w, _ in sets[18, 'unique']], [lp.PROBE, '0111101'+lp.PROBE[7:]])
        for key in ('possible_first', 'possible_last', 'possible_full'):
            self.assertEqual(search.lower_bound(10)[key], 0)

    def test_free_ends(self):
        def outcomes(tail):
            results = []
            for r in range(3):
                t,s,_,events = settle('200'+'2020'*r+tail)
                results.append((tuple(events), rf.Products.from_row(s,t)))
            return tuple(zip(*results))

        self.assertEqual(outcomes('21000112100')[0], ((5,), (5,), (5,)))
        a,b = outcomes('1'),outcomes('01')
        self.assertEqual(a[0], b[0])
        self.assertEqual((len(a[1][0].molecules),len(b[1][0].molecules)), (2,1))
        a,b = outcomes('012000'),outcomes('012020')
        self.assertEqual(a[0], b[0])
        for x,y in zip(a[1],b[1]):
            self.assertEqual(x.units, y.units)
            self.assertEqual([v for v,_ in x.molecules], [v for v,_ in y.molecules])
            self.assertNotEqual(x.molecules,y.molecules)
        hits = {}
        for width in range(12):
            for r in lp.free_words(width):
                last, first, full = search.terminal_tests(r)
                if full:
                    hits.setdefault(width, []).append(r)
                    if width<11:
                        self.assertTrue(last)
        self.assertEqual({k:len(v) for k,v in hits.items()}, {9:1,10:3,11:6})
        self.assertEqual(hits[9], ['210002100'])
        self.assertEqual(sorted(r for r in hits[11] if not any(search.terminal_times(r))),
                         ['21001112000','21001112020'])

    def test_horizontal_seeds(self):
        for w in (lp.PROBE, rf.SILENT):
            family = rf.derive(w)
            for m in (1, 2, 4, 6, 10, 11):
                seed, epoch = lp.horizontal(m, capacity=11, word=w)
                state, events = prepare(seed[:2*epoch])
                self.assertFalse(events)
                self.assertEqual(state.lstrip('0'), lp.A*m)
                answer = classify(seed)
                self.assertEqual(answer['escaped'], [epoch+t for t in family.result(m).response])
                self.assertEqual(len(answer['molecules']), family.result(m).molecules)
                self.assertEqual(len(answer['units']), family.result(m).units)


if __name__ == '__main__':
    unittest.main()
