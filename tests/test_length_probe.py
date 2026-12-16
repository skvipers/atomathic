from itertools import product
from random import Random
import unittest

from experiments.matter.formation import classify, prepare
from experiments.matter.inverter import frames, sweep
from experiments.signals import length_probe as lp
from experiments.signals import length_search as ls
from experiments.signals.probe_design import design
from experiments.matter.inverter import free_m


class LengthProbeTest(unittest.TestCase):
    def test_exact_certificates(self):
        results = lp.audit()
        self.assertEqual([(v['length'], v['pulses']) for v in results.values()],
                         [(53, 18), (59, 16), (65, 15), (179, 37), (113, 31)])
        self.assertEqual(lp.minimum_marker(), [lp.AFTER])
        self.assertEqual(lp.minimum_marker(13, True),
                         ['2100110012020', '2210111102210', lp.FIRST_AFTER])
        self.assertEqual(len(lp.bulk()), 60)
        self.assertEqual(lp.threshold(53), 62)

    def test_optimal_schedule_design(self):
        result = design(53, 18)
        self.assertEqual(len(result['boundaries']), 3)
        self.assertEqual((result['final_shapes'], result['passing_shapes']), (112, 2))
        self.assertEqual(result['schedules'], 16846512)
        self.assertEqual(list(result['weights'].items())[:2], [(17, 10), (18, 81)])
        self.assertEqual(result['hits'], [lp.PROBE, '0111101'+lp.PROBE[7:]])
        self.assertEqual(ls.lower_bound(12)['possible_last'], 0)

    def test_all_read_modes(self):
        for m in range(1, 81):
            for marked in (True, False):
                e = lp.measure(m, '00011', lp.MARK) if marked else lp.measure(m)
                self.assertEqual(e['response'][-1], lp.last(m, marked))
                self.assertEqual(lp.decode(e['response'][-1], marked), m)
            a = lp.measure(m, '00011', lp.FIRST_MARK)
            self.assertEqual(lp.decode_first(a['response'][0]), m)
            b = lp.measure(m, lp.FIRST)
            self.assertEqual(lp.decode_direct(b['response'][0]), m)
            self.assertEqual(lp.decode_fast(lp.measure(m, lp.FAST)['response'][0]), m)
            self.assertEqual([x+174 for x in a['response']], b['response'])
        for t in (0, 9, 54, 57, 61):
            with self.assertRaises(ValueError):
                lp.decode(t)

    def test_reader_stops_without_a_length_bound(self):
        for mode, (cmd, tail, first, decoder, start, offsets) in lp.READERS.items():
            for n in range(1, 21):
                actual = lp.measure(n, cmd, tail)['response']
                stop = actual[0] if first else len(cmd) if n < start else actual[0]+2
                signal = (int(t in actual) for t in range(stop+1))
                d = lp.observe(mode, signal)
                self.assertEqual((d['known'], d['stamp'], d['decoded']),
                                 (stop, actual[0 if first else -1], n))
                self.assertEqual(lp.timestamp(mode, n), d['stamp'])
                if n >= start:
                    q, r = divmod(n-start, 3)
                    self.assertEqual(d['stamp'], offsets[r]+6*q)
                with self.assertRaises(ValueError):
                    lp.observe(mode, (int(t in actual) for t in range(stop)))

    def test_fixed_epoch_binary_tapes(self):
        for marked, first in [(True, False), (False, True), (False, False)]:
            epochs = set()
            for m in range(1, 17):
                seed, epoch = lp.horizontal(m, marked, 16, first=first)
                epochs.add(epoch)
                state, signals = prepare(seed[:2*epoch])
                suffix = lp.FIRST_MARK if first else lp.MARK if marked else ''
                self.assertEqual(state.lstrip('0'), (lp.A*m+suffix).rstrip('0'))
                self.assertFalse(signals)
                if first:
                    self.assertEqual(seed[17:19], '11')
                else:
                    self.assertNotIn('11', seed)
                expected = lp.measure(m, '00011' if suffix else lp.PROBE, suffix)
                d = classify(seed)
                self.assertEqual(d['escaped'], [epoch+t for t in expected['response']])
                if m <= 8:
                    end = 2*epoch+250
                    row = {end-2*v: 1 for v in d['units']}
                    row.update({2*u+1-end: 1 for u in d['escaped']})
                    for v, p in d['molecules']:
                        row.update(free_m(p, v, end, len(seed)//2))
                    self.assertEqual(list(frames(seed, end))[-1], row)
            self.assertEqual(len(epochs), 1)

    def test_rebuild(self):
        for m in range(1, 35):
            d = lp.rebuild(m)
            self.assertEqual(d['count'], m)
            self.assertEqual(d['steps'], 42*m-18)
            self.assertEqual(d['final'], '0'*(7*m-1)+lp.A*m)
            if m <= 5:
                seed, epoch = lp.horizontal(m)
                tape = list(seed[:2*epoch].ljust(2*(epoch+d['steps']), '0'))
                for t in d['inputs']:
                    tape[2*(epoch+t)+1] = '1'
                row = classify(''.join(tape))
                self.assertEqual(len(row['molecules']), m)
                self.assertEqual(row['escaped'], [epoch+t for t in d['outputs']])

    def test_symbolic_law(self):
        self.assertTrue(ls.separates(lp.PROBE))
        self.assertTrue(ls.separates(lp.FEWER))
        self.assertFalse(ls.separates(lp.PROBE, first=True))
        self.assertTrue(ls.separates(lp.FIRST, first=True))
        self.assertTrue(ls.separates(lp.FAST, first=True))
        self.assertFalse(ls.separates('00011'))
        self.assertFalse(ls.separates('1'))
        self.assertEqual(ls.census(23), dict(stationary=7719601, wave=669007, undecided=0))
        rng = Random(369)
        for t in [5, 11, 17, 26, 34, 41]:
            for _ in range(30):
                w = ''.join(rng.choices('01', k=t))
                law = ls.endpoint_certificate(w)
                start = law['threshold']
                for i in range(7):
                    m = start+i
                    if law['kind'] == 'stationary':
                        expected = lp.measure(start, w)['response']
                    else:
                        m0, p, a = law['rays'][i % 3]
                        expected = list(p)+[y+6*((m-m0)//3) for y in a]
                    self.assertEqual(lp.measure(m, w)['response'], expected)

    def test_uniform_window(self):
        for steps in range(1, 9):
            m = lp.threshold(steps)
            for w in map(''.join, product('01', repeat=steps)):
                outputs = []
                for n in (m, m+1, 2*m+7):
                    s = lp.A*n
                    trace = []
                    for bit in w:
                        s, y = sweep(s, int(bit))
                        trace.append(y)
                    outputs.append(tuple(trace))
                self.assertEqual(len(set(outputs)), 1)
