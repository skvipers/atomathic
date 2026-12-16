from collections import Counter
from itertools import product
import json
import unittest

from experiments.observers import chaos
from experiments.logic import replay
from experiments.logic import rewrite as m
from experiments.logic import wake


class RewriteTests(unittest.TestCase):
    def test_graph_and_study(self):
        data = m.example()
        self.assertEqual(data, json.loads(json.dumps(m.study())))
        self.assertEqual((data['checked'], data['changed']), (3456, 3024))
        for v, row in data['graph'].items():
            self.assertEqual(len(row), len(set(row)))
            for w in row:
                self.assertIn(v, data['graph'][w])

    def test_periods_independently(self):
        graph, starts = m.network()
        names = tuple(graph)
        idx = {v: i for i, v in enumerate(names)}
        ports = tuple(tuple(idx[u] for u in row) for row in graph.values())
        for row, phases in product(m.example()['observer']['rows'], wake.PHASES):
            pair = tuple(row['words'])
            q = replay.initial(starts, pair, phases)
            pulses = [(idx[u], idx[v]) for u, v in q]
            frames = row['period']*42
            final = []
            _, period, path, _, _ = chaos.simulate(ports, pulses, frames, True,
                                                  trace=frames*9, state_out=final)
            self.assertEqual(period, frames)
            self.assertEqual(final, pulses)
            actual = [(j//9+1, j % 9, names[w]) for j, (_, _, w, _) in enumerate(path)
                      if names[w].startswith('O')]
            expected = []
            for n in range(row['period']):
                a, b = pair
                k = sum(x != a[0] for x in a[1:])
                expected.append((n*42+(25, 15, 5)[phases[k]], 6+k, 'O'+str(k)))
                pair = (f"{int(b, 2) ^ (4 >> k):03b}", a)
                frame = [(names[u], names[v]) for _, u, v, _ in path[(n+1)*378-9:(n+1)*378]]
                self.assertEqual(frame, m.encode(starts, pair, phases, not n % 2))
            self.assertEqual(actual, expected)
            self.assertEqual(''.join(x[2][1] for x in actual), row['outputs']*2)

    def test_inverse_inside_instruction(self):
        g, starts = m.network()
        for pair in m.PAIRS:
            q = m.encode(starts, pair, (0, 1, 2))
            for n in (1, 7, 17, 26, 30, 43, 107):
                end = m.run(g, q, n)[0]
                self.assertEqual(m.run(g, end, n, reverse=True)[0], q)

    def test_reduced_model(self):
        windows = m.observer()['windows']
        self.assertEqual(windows[-2]['ambiguous'], {'11011': ['0', '2']})
        self.assertFalse(windows[-1]['ambiguous'])
        counts = Counter()
        for p in m.PAIRS:
            reduced = tuple(map(m.reduce_word, p))
            self.assertEqual(m.reduced_step(reduced), tuple(map(m.reduce_word, m.prediction(p))))
            path = m.orbit(p, m.prediction)
            series = ''.join(str(replay.value(x)) for x, _ in path)
            counts[series[:6]] += 1
            self.assertEqual(m.example()['observer']['forecast'][series[:6]], series[6])
            self.assertEqual((series+series).index(series, 1),
                             len(path)//2)
        self.assertEqual(Counter(counts.values()), {4: 16})
