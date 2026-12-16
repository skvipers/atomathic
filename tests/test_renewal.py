import unittest

from experiments.matter.formation import classify, prepare
from experiments.matter.inverter import frames, sweep
from experiments.signals import length_probe as lp
from experiments.signals import renewal as r
from experiments.matter.inverter import free_m


class RenewalTest(unittest.TestCase):
    def test_exact_blocks(self):
        self.assertTrue(r.audit())
        for wrong in (True, 0, -1, 1.5):
            with self.assertRaises(ValueError):
                r.forecast(wrong)
        with self.assertRaises(ValueError):
            next(r.controller('unknown'))

    def test_blind_controller(self):
        for m in range(1, 35):
            for mode in r.MODES:
                d = r.experiment(m, mode)
                self.assertEqual(d['count'], m)
                self.assertEqual(d['pulses'], len(d['inputs']))
                self.assertEqual(d['duration'], d['inputs'][-1]+1)
                if m >= 2:
                    self.assertEqual(d['steps']-d['duration'], 11)
                self.assertEqual(d['final'], '0'*d['shift']+r.A*m)
                if mode == 'mark':
                    self.assertEqual(d['outputs'], [6*m+28])
                elif mode == 'wave':
                    self.assertEqual(d['outputs'], lp.measure(m, lp.FEWER)['response'])
                else:
                    self.assertEqual(d['outputs'], lp.rebuild(m)['outputs'])

    def test_independent_horizontal(self):
        for mode in ('mark', 'wave'):
            for m in (1, 2, 3, 4, 5, 6, 8, 10):
                d = r.experiment(m, mode, capture=True)
                w = ''.join('1' if i in d['inputs'] else '0' for i in range(d['steps']))
                seed, epoch = lp.horizontal(m, capacity=10, word=w)
                s, early = prepare(seed[:2*epoch])
                self.assertFalse(early)
                self.assertEqual(d['rows'][0], s.lstrip('0'))
                self.assertEqual(d['rows'][-1], d['final'])
                for i, bit in enumerate(w):
                    self.assertEqual(sweep(d['rows'][i], int(bit))[0], d['rows'][i+1])
                ans = classify(seed)
                self.assertEqual(ans['escaped'], [epoch+t for t in d['outputs']])
                self.assertFalse(ans['units'])
                self.assertEqual(len(ans['molecules']), m)
                t = len(seed)+180
                final = {2*u+1-t: 1 for u in ans['escaped']}
                for v, phase in ans['molecules']:
                    final.update(free_m(phase, v, t, len(seed)//2))
                self.assertEqual(final, list(frames(seed, t))[-1])

    def test_repeat_without_reset(self):
        for m in (1, 5, 12):
            state = r.A*m
            offset = 0
            for mode in ('mark', 'wave', 'mark', 'counter', 'wave'):
                reader = r.controller(mode)
                b = next(reader)
                for _ in range(42*m+80):
                    state, y = sweep(state, b)
                    try:
                        b = reader.send(y)
                    except StopIteration as result:
                        self.assertEqual(result.value, m)
                        break
                else:
                    self.fail('No return to the start phase')
                offset += r.forecast(m, mode)['shift']
                self.assertEqual(state, '0'*offset+r.A*m)

    def test_long_formulas(self):
        for m in [11, 12, 13, 48, 10**6, 10**120]:
            a, b, c = [r.forecast(m, k) for k in r.MODES]
            self.assertLess(b['pulses'], a['pulses'])
            self.assertLessEqual(c['pulses'], b['pulses'])
            self.assertLessEqual(c['steps'], 22*m+30)
            self.assertLessEqual(3*c['pulses'], 7*m+39)


if __name__ == '__main__':
    unittest.main()
