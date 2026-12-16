from itertools import product
import json
import unittest

from experiments.logic import branch
from experiments.observers import chaos
from experiments.logic import ripple as r
from experiments.logic import ripple_check


class RippleTests(unittest.TestCase):
    def test_graph(self):
        for width in (1, 3):
            graph, edges, muted = r.network(width)
            self.assertEqual(len(graph), 3588*width)
            self.assertEqual(len(muted), 6*width)
            self.assertEqual(len(edges), width)
            for v, row in graph.items():
                self.assertEqual(len(row), len(set(row)))
                self.assertTrue(all(v in graph[u] for u in row))
                self.assertLessEqual(len(row), 50)
                self.assertTrue(all(abs(int(v.split(':')[0])-int(u.split(':')[0])) <= 1
                                    for u in row))

    def test_one_column_all_valid_inputs(self):
        model = r.Circuit(1)
        for a, b, s, t, carry, phase, cut in product(range(2), range(2), range(2),
                                                    range(2), range(2), range(4), range(2)):
            x = a if phase < 2 else 0 if cut else s
            out, digit = divmod(x+b+carry, 2)
            returning = phase % 2
            start = r.encode(model.edges, (a, b, s, t, carry if returning else 0),
                             head=4*phase+2*(out if returning else carry))
            end = branch.run(model.cut if cut else model.forward, start, r.STRIDE)[0]
            values = (a, b, s ^ (digit if phase == 1 else 0),
                      t ^ (digit if phase == 3 else 0), 0 if returning else carry)
            expected = r.encode(model.edges, values, head=4*((phase+1)%4)+2*(carry if returning else out))
            self.assertEqual(end, expected)

    def test_three_circuits(self):
        for cut, period, output in [(False, 80, 19), (True, 40, 7)]:
            data = r.experiment(3, 5, 7, cut)
            self.assertEqual(data['period'], period)
            rows = data['rows']
            self.assertEqual(rows[10]['S'], 12)
            self.assertEqual(rows[20]['T'], output)
            self.assertEqual(rows[-1], rows[0])
            self.assertTrue(all((row['A'], row['B']) == (5, 7) for row in rows))
            self.assertTrue(all(not row['H'] and not row['carry'] for row in rows[::10]))
            if not cut:
                self.assertEqual([(row['S'], row['T']) for row in rows[::20]],
                                 [(0, 0), (12, 19), (0, 20), (12, 7), (0, 0)])
        self.assertEqual(r.experiment(2, 0, 0)['period'], 16)

    def test_independent_simulator(self):
        width = 4
        graph, edges, _ = r.network(width)
        names = tuple(graph)
        ids = {v: i for i, v in enumerate(names)}
        ports = tuple(tuple(ids[u] for u in row) for row in graph.values())
        start = r.encode(edges, (3, 3, 0, 0, 0))
        pulses = [(ids[u], ids[v]) for u, v in start]
        end = []
        chaos.simulate(ports, pulses, 4*width*r.STRIDE, True, state_out=end)
        actual = [(names[u], names[v]) for u, v in end]
        self.assertEqual(actual, r.encode(edges, (3, 3, 6, 9, 0)))
        back = branch.turn_table(graph, reverse=True)
        self.assertEqual(branch.run(back, actual, 4*width*r.STRIDE, reverse=True)[0], start)

    def test_bounds_and_record(self):
        for args in [(0, 0, 0), (9, 0, 0), (3, -1, 0), (3, 0, 8), (2, True, 0), (3, 1, 1, 1)]:
            with self.assertRaises(ValueError):
                r.experiment(*args)
        data = json.loads(r.DATA.read_text(encoding='utf-8'))
        self.assertEqual(data['exhaustive'][0], ripple_check.verify(1))
        self.assertEqual(data['prefilled'], dict(width=2, cases=256, copies=64))
        self.assertEqual(ripple_check.verify_prefilled(1)['cases'], 16)
        self.assertEqual(sum(row['cases'] for row in data['exhaustive']), 340)
        self.assertEqual(data['examples']['max_output'], 765)
