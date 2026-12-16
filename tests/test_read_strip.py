from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest

from experiments.matter.inverter import sweep
from experiments.signals.length_probe import FAST, FEWER, FIRST, LIGHT, PROBE, measure
from experiments.matter.m_counter import A, block
from experiments.signals.pair_return import QUINT, query
from experiments.signals.renewal import experiment
from experiments.signals import read_bound as base
from experiments.signals import read_strip as strip
from experiments.signals import strip_dual as dual


class StripCertificateTest(unittest.TestCase):
    def test_integer_certificate(self):
        a, _ = strip.constants()
        self.assertEqual(a, dict(width=5, reward=1020000, space=-240000, flux=12000,
                                 gain=48000, rectangles=125874, terminals=648, states=320, edges=888,
                                 initial=-1356000, stored=2, correction=-1, offset=516000,
                                 cost=864000, rate=208500, extra=1078500,
                                 mix=((830400,4800,28800), (690000,36000,216000))))
        self.assertEqual(strip.recovery(10**6, width=5),
                         dict(minimum_pulses=55555, minimum_steps=230209))
        self.assertEqual(strip.bound(4800, PROBE, width=5),
                         dict(initial=4800, width=5, fee=9887584, max_molecules=4584, minimum_loss=216))
        b, _ = strip.constants(6)
        self.assertEqual((b['rectangles'], b['terminals']), (377622, 1530))
        self.assertGreater(21*b['gain'], b['reward'])
        self.assertEqual(strip.recovery(10**6), dict(minimum_pulses=71428, minimum_steps=230209))
        self.assertEqual(strip.bound(4800, PROBE)['max_molecules'], 4582)
        for width, k, shift in ((5,18,10), (6,14,14)):
            for p in (1, 2, 9, 20, 100, 10**12):
                self.assertEqual(strip.recovery(k*p+shift,width=width)['minimum_pulses'], p)
                self.assertEqual(strip.recovery(k*p+shift+1,width=width)['minimum_pulses'], p+1)

    def test_dual_certificates(self):
        info = dual.audit()
        self.assertEqual(info['eligible'], [109378, 109215, 109155])
        self.assertEqual([info[k]['rhs'] for k in ('4', 'p', 't', 'r', 'M')],
                         [-3, -216, -139, -255, -1278])
        scale, rows = dual.load()['4']
        del rows[next(iter(rows))]
        with self.assertRaises(ArithmeticError):
            dual.combine(4, '4', scale, rows)

    def test_input_budget(self):
        for m in (1,2,48,4800,10**6,10**40):
            for k in range(1,10):
                minimum = strip.recovery(m,max_ratio=k)['minimum_pulses']
                self.assertLessEqual(strip.recovery(m,steps=k*minimum)['minimum_pulses'], minimum)
                self.assertLessEqual(strip.recovery(m)['minimum_steps'], k*minimum)
                if minimum > 1:
                    time = k*(minimum-1)
                    x = strip.recovery(m,steps=time)
                    self.assertTrue(x['minimum_pulses'] >= minimum or x['minimum_steps'] > time)
        for bad in (False,0,1.5):
            with self.assertRaises(ValueError):
                strip.recovery(10,max_ratio=bad)
        with self.assertRaises(ValueError):
            strip.bound(1,PROBE,width=6)

    def test_edges_in_a_physical_run(self):
        # Build the actual diagonals and all column histories independently
        # of the 320-state graph. Stop on the first crossing of K-5.
        for path in (strip.WEIGHTS, strip.WIDE):
            self.check_tapes(path)

    def check_tapes(self, path):
        width = strip.header(path)[0]
        reward, space, flux, cap, rate, p, f, q = strip.load(path)
        events = base.motion()
        rng = Random(402)
        for word in [PROBE, FAST, '00011', QUINT, '']+[
                ''.join(rng.choices('01', k=60)) for _ in range(10)]:
            m = 11
            K = 4*m-(width-1)
            w = base.ZERO+word+'0'*(10*m+10)
            inputs = [w]
            for c in A*m:
                inputs.append(base.column(int(c), inputs[-1])[1])
            rows = [A*m]
            for b in w:
                rows.append(sweep(rows[-1], int(b))[0])

            def history(v, t):
                return inputs[v][t:t+6]

            def cells(v, t, n):
                return rows[t].ljust(4*m, '0')[v:v+n]

            d = 0
            state = base.START
            for t in range(len(w)-6):
                tile, h = state
                self.assertEqual((tile, h), (cells(d, t, 4), history(d, t)))
                c = inputs[d][t+6]
                after, crossed = events[tile, h, c]
                far = base.current(tile, h, c, (K-d) % 4)
                self.assertEqual(far, inputs[K][t:t+7])
                self.assertEqual(tile[(K-d) % 4:]+tile[:(K-d) % 4], cells(K, t, 4))
                end = d+len(crossed)
                self.assertLessEqual(end, K)
                actual = sum(p[cells(i, t+1, width), history(i, t+1)] for i in range(d, end))
                self.assertEqual(actual, strip.released(crossed, p, width))
                if end >= K-5:
                    rest = sum(p[cells(i, t+1, width), history(i, t+1)] for i in range(end, K))
                    self.assertEqual(rest, strip.remainder(after, K-end, p, width))
                    break
                d, state = end, after

    def test_external_words_and_six_zero_suffix(self):
        for width in (5,6):
            self.check_binary(width)
        a, f = strip.constants()
        with self.assertRaisesRegex(ArithmeticError, 'Unpaid cycle'):
            strip.allowance(f, a['flux'], 0, a['rate']-1)

    def check_binary(self, width):
        a, f = strip.constants(width)
        for n in range(11):
            for w in map(''.join, product('01', repeat=n)):
                value = strip.charge(w, f, width)
                self.assertGreaterEqual(value, 0)
                fee = value+a['flux']*base.runs(w)
                self.assertLessEqual(fee, a['cost']*w.count('1'))
                self.assertLessEqual(fee, a['rate']*n+a['extra'])
                for slope, rate, extra in a['mix']:
                    self.assertLessEqual(fee, slope*w.count('1')+rate*n+extra)

    def test_reference_protocols(self):
        for m in (1, 2, 3, 10, 48, 80, 120, 260):
            for w in (PROBE, FEWER, FAST, FIRST, LIGHT):
                self.assertLessEqual(len(measure(m, w)['molecules']),
                                     strip.bound(m, w)['max_molecules'])
            if m < 100:
                for mode in ('counter', 'mark', 'wave'):
                    d = experiment(m, mode)
                    self.assertLessEqual(strip.recovery(m)['minimum_pulses'], len(d['inputs']))
                    self.assertLessEqual(strip.recovery(m)['minimum_steps'], d['inputs'][-1]+1)
                self.assertGreaterEqual(strip.bound(m, query(m))['max_molecules'], m)

    def test_bad_certificate(self):
        with TemporaryDirectory() as root:
            file = Path(root)/'broken.txt'
            src = strip.WEIGHTS.read_text('ascii')
            line = next(s for s in src.splitlines() if s.startswith('P 01212 '))
            row = line.split()
            row[2] = '10000000'
            file.write_text(src.replace(line, ' '.join(row)), 'ascii')
            with self.assertRaisesRegex(ArithmeticError, 'Negative interior'):
                strip.audit(file)
        for n in (False, 0, 1.5):
            with self.assertRaises(ValueError):
                strip.recovery(n)


if __name__ == '__main__':
    unittest.main()
