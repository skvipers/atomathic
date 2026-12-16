from itertools import product, permutations
from math import lcm
import unittest

from experiments.logic import branch
from experiments.observers import chaos
from experiments.logic import tape
from experiments.logic import tape_rules as rules


class TapeTests(unittest.TestCase):
    def check_graph(self, model):
        g = model['graph']
        for v, row in g.items():
            self.assertEqual(len(row), len(set(row)))
            self.assertTrue(all(v in g[u] for u in row))

    def test_cells(self):
        for n in (2, 3, 5, 12):
            model = tape.network(n)
            self.check_graph(model)
            self.assertEqual(len(model['graph']), 46*n)
            self.assertEqual(sum(map(len, model['graph'].values())), 120*n)
        self.assertEqual(tape.plain_trials(4), 128)
        self.assertEqual(tape.example()['joint'], 512*27*4)
        self.assertEqual(tape.example()['plain'],
                         [dict(n=n, checked=2*n*(1 << n)) for n in range(2, 10)])

    def test_orbits(self):
        for row in tape.example()['orbits']:
            n = row['n']
            self.assertEqual(row['maximum'], 2*lcm(n, 2*n-2))
            self.assertEqual(sum(int(k)*v for k, v in row['cycles'].items()), 2*n*2**n)
            if n <= 8:
                self.assertEqual(tape.orbits(n)['cycles'], {int(k): v for k, v in row['cycles'].items()})
        self.assertEqual(tape.period_and_drift('1000000', 0, 0), (168, -1))

    def test_joint_controls(self):
        for n in (2, 4, 9):
            model = tape.network(n, True)
            self.check_graph(model)
            phases = (1, 2, 0)
            for steer, feedback in product((False, True), repeat=2):
                muted = (() if steer else (tape.OUT, tape.BACK)) + (
                    () if feedback else (tape.SEND, tape.RECEIVE))
                table = branch.turn_table(model['graph'], muted_nodes=muted)
                seen = set()
                for word, b in product(('000', '001', '100'), '01'):
                    state = ('0'*(n-1)+b, n-1, 1, (word, '111', '010'), (0, 2, 1))
                    for _ in range(8):
                        t, p, d, words, order = state
                        q = tape.encode(model, t, p, d, words, phases, order)
                        end, events, _ = branch.run(table, q, tape.JOINT)
                        seen.add((events[0][2], t[p]))
                        state = tape.prediction(*state, steer=steer, feedback=feedback)
                        t, p, d, words, order = state
                        self.assertEqual(end, tape.encode(model, t, p, d, words, phases, order))
                self.assertEqual(seen, set(product(('O0', 'O1', 'O2'), '01')))

    def test_independent_simulator(self):
        for model in (tape.network(5), tape.network(5, True),
                      rules.network(5, rules.RELATIVE)):
            g = model['graph']
            names = tuple(g)
            ids = {v: i for i, v in enumerate(names)}
            ports = tuple(tuple(ids[u] for u in row) for row in g.values())
            words = ('000', '001', '111') if model['starts'] else None
            state = ('11001', 3, 0, words, branch.ORDER)
            start = tape.encode(model, *state[:4])
            pulses = [(ids[u], ids[v]) for u, v in start]
            size = model['stride']*len(pulses)
            path = chaos.simulate(ports, pulses, 30*model['stride'], True, trace=30*size)[2]
            for i in range(1, 31):
                state = tape.prediction(*state)
                expected = tape.encode(model, *state[:4], order=state[4])
                self.assertEqual([(names[v], names[w]) for _, v, w, _ in
                                  path[i*size-len(pulses):i*size]], expected)

    def test_counter(self):
        self.assertEqual(rules.counter_cycle(3), ([0, 4, 12, 16, 28, 32, 40, 44], 58))
        for width in (1, 2, 4, 5):
            marks, period = rules.counter_cycle(width)
            self.assertEqual(len(marks), 2**width)
            self.assertEqual(period, 8*2**width-6)
        self.assertEqual(rules.verify(3, rules.COUNTER, rules.MOVES), 96)

    def test_compiler(self):
        for rule in permutations(range(4)):
            self.assertEqual(rules.verify(3, rule), 48)
        rule = (4, 2, 0, 5, 3, 1)
        self.check_graph(rules.network(4, rule, (-1, 1, 1)))
        self.assertEqual(rules.verify(4, rule, (-1, 1, 1)), 192)
        for rule in ((1, 2, 1, 2), (), (1, 0, 2)):
            with self.assertRaises(ValueError):
                rules.network(3, rule)
