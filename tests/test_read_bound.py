from fractions import Fraction
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest

from experiments.matter.formation import settle
from experiments.matter.inverter import sweep
from experiments.signals.length_probe import FAST, FEWER, FIRST, LIGHT, PROBE, measure, rebuild
from experiments.signals.length_search import endpoint_certificate
from experiments.matter.m_counter import A, EVEN_READ, READ, block
from experiments.matter.run_bound import column, runs
from experiments.signals import read_bound as rb


class RecoveryBoundTest(unittest.TestCase):
    def test_integer_certificate(self):
        proof = rb.audit()
        self.assertEqual(proof, dict(rectangles=125874, terminals=648, states=80,
                                     steps=222, marks=118, longest=6, cap=66202,
                                     space=2760, time=460, gain=6900, initial=-46320,
                                     fluctuation=4600, span=5060))
        self.assertGreater(Fraction(proof['gain'], 5*proof['cap']), Fraction(1, 48))
        self.assertEqual((len(rb.histories(6)), len(rb.histories(7))), (238, 518))

    def test_time_free_flux(self):
        self.assertEqual(rb.flow(), dict(states=320, edges=888, fluctuation=4140,
                                          stored=2, space=1380, flux=1840,
                                          gain=3680, offset=64720, cost=332850))
        self.assertLess(rb.max_length(100), rb.gap_limit(100))
        with self.assertRaisesRegex(ArithmeticError, 'Unpaid cycle'):
            rb.flow_audit(rb.audit(), rb.load()[6], space=1381, flux=1840)

    def test_current_at_every_relative_offset(self):
        # Direct 7-step evolution of a long periodic suffix. No advance loop.
        states, edges = rb.current_graph()
        self.assertEqual(len(states), len(set(states)))
        for ((tile, h), offset), _, c, far, events in edges:
            for k in (8+offset, 16+offset):
                self.assertEqual(far, block((tile*6)[:k], h+c)[1])
            k = len(events)+(offset-len(events)) % 4
            self.assertEqual(far, block((tile*3)[:k], h+c)[1])

    def test_wrong_local_certificate(self):
        with TemporaryDirectory() as root:
            file = Path(root)/'wrong.txt'
            src = rb.WEIGHTS.read_text('ascii')
            line = next(s for s in src.splitlines() if s.startswith('Z '))
            file.write_text(src.replace(line, line.rsplit(' ', 1)[0]+' 1000000000'), 'ascii')
            with self.assertRaisesRegex(ArithmeticError, 'Unpaid rectangle'):
                rb.audit(file)

    def test_arbitrary_final_products(self):
        words = rb.free_windows()
        self.assertIn(('11111', rb.ZERO), words)
        self.assertIn(rb.VAC, words)
        self.assertIn(('20002', rb.ZERO), words)
        self.assertTrue(any('2' in h for s, h in words))

    def test_first_disagreements_from_independent_columns(self):
        # Direct evaluation of every time history at fixed spatial cuts.
        rng = Random(379)
        events = rb.motion()
        for w in [PROBE, FAST, '00011', READ]+[
                ''.join(rng.choices('01', k=30)) for _ in range(12)]:
            tape = A*19
            histories = [rb.ZERO+w+'0'*55]
            for c in tape:
                histories.append(column(int(c), histories[-1])[1])
            frontier, state = 0, rb.START
            for t in range(6, len(histories[0])):
                s, h = state
                self.assertEqual(h, histories[frontier][t-6:t])
                self.assertEqual(s, block(tape[frontier:frontier+4],
                                          histories[frontier][:t-6])[0])
                c = histories[frontier][t]
                k = len(tape)-4
                if frontier+6 <= k:
                    self.assertEqual(rb.current(s, h, c, (k-frontier) % 4), histories[k][t-6:t+1])
                state, crossed = events[s, h, c]
                rec = []
                while frontier <= len(tape)-4 and (
                        histories[frontier][t] != histories[frontier+4][t]):
                    p = histories[frontier]
                    start = block(tape[frontier:frontier+4], p[:t-6])[0]
                    rec.append((start, p[t-6:t+1]))
                    frontier += 1
                if frontier > len(tape)-4:
                    break
                self.assertEqual(tuple(rec), crossed)

    def test_finite_read_and_unlimited_recovery(self):
        self.assertEqual(rb.bound(4800, PROBE),
                         dict(initial=4800, runs=13, fee=72000, offset=174900,
                              minimum_loss=100, max_products=4713))
        self.assertEqual(rb.recovery_budget(4800),
                         dict(minimum_steps=199, minimum_pulses=53))
        self.assertEqual(rb.recovery_budget(4800, 14400)['minimum_pulses'], 80)
        self.assertEqual(rb.recovery_budget(10**6)['minimum_pulses'], 11056)
        for p in (1, 2, 5, 10, 100):
            upper = rb.max_length(p)
            self.assertEqual(rb.recovery_budget(upper)['minimum_pulses'], p)
            self.assertEqual(rb.recovery_budget(upper+1)['minimum_pulses'], p+1)
        for m in (1, 2, 3, 10, 48, 129, 300):
            for word in (PROBE, FAST, FEWER, LIGHT, FIRST):
                result = measure(m, word)
                edges = result['response']
                g = sum(i == 0 or t > edges[i-1]+1 for i, t in enumerate(edges))
                cost = len(result['molecules'])+len(result['units'])+g
                self.assertLessEqual(cost, rb.bound(m, word)['max_products'])
            if m <= 48:
                actual = rebuild(m)
                length = max(actual['inputs'])+1
                need = rb.recovery_budget(m, length)
                self.assertLessEqual(need['minimum_steps'], length)
                self.assertLessEqual(need['minimum_pulses'], len(actual['inputs']))

    def test_binary_fee_with_arbitrary_pauses(self):
        for size in range(10):
            for word in map(''.join, product('01', repeat=size)):
                f = rb.bound(1, word)['fee']
                p, g = word.count('1'), runs(word)
                self.assertLessEqual(f, 132480*(p-g))
                self.assertLessEqual(f+331010*g, 165505*(size+1))

    def test_control_reads_one_predicate(self):
        # A non-destructive test of m > 1 may saturate above a threshold.
        for w in (READ, EVEN_READ):
            self.assertEqual(endpoint_certificate(w)['kind'], 'stationary')
            for m in range(1, 15):
                state, out = A*m, []
                for i, b in enumerate(w):
                    state, y = sweep(state, int(b))
                    if y:
                        out.append(i)
                self.assertEqual(out, [13] if m > 1 else [])
                self.assertEqual(settle(state)[0], 0)
                self.assertEqual(state.lstrip('0'), A*m)
        # With no input, identical outputs make the premise false.
        self.assertLess(rb.bound(4800, '')['max_products'], 4800)
        self.assertEqual(measure(5, '')['response'], measure(6, '')['response'])

    def test_invalid_queries(self):
        for m, word in ((True, '1'), (0, ''), (4, '2'), (1, None)):
            with self.assertRaises(ValueError):
                rb.bound(m, word)
        with self.assertRaises(ValueError):
            rb.max_length(-1)
        with self.assertRaises(ValueError):
            rb.recovery_budget(2, -1)
