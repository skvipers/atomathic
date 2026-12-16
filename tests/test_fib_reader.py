from itertools import product
import json
import unittest

from experiments.observers import chaos
from experiments.logic import fib_errors as err
from experiments.logic import fib_reader as reader
from experiments.logic import fib_sensor
from experiments.logic import fibonacci


class ErrorTests(unittest.TestCase):
    def test_exact_windows(self):
        for row in err.records():
            n = row['bits']
            if n <= 4:
                self.assertEqual(json.loads(json.dumps(err.limits(n))), row)
            for i, key in enumerate(('clean', 'detect', 'correct')):
                left, right = row[key]['signals']
                self.assertEqual(sum(a != b for a, b in zip(left, right)), i)
                self.assertEqual(len(left)+1, row[key]['length'])
                for pair, word in zip(row[key]['pairs'], row[key]['signals']):
                    self.assertEqual(fib_sensor.observe(n, *pair, len(word)), word)
        self.assertEqual([err.records()[-1][k]['length'] for k in ('clean', 'detect', 'correct')],
                         [24, 28, 34])

    def test_all_small_faults(self):
        for n in (1, 2, 3):
            limits = err.records()[n-1]
            for pair in product(range(1 << n), repeat=2):
                clean = fib_sensor.observe(n, *pair, limits['correct']['length'])
                self.assertEqual(err.decode(n, clean), {pair: [None]})
                for j in range(len(clean)):
                    self.assertEqual(err.decode(n, err.flip(clean, j)), {pair: [j]})
                for marked in (True, False):
                    count = limits['detect']['length'] if marked else 2*limits['clean']['length']
                    clean = fib_sensor.observe(n, *pair, count)
                    for j in range(count):
                        other = clean[:j]+clean[j+1:]
                        settings = dict(position=j) if marked else dict(half=int(j>=count//2))
                        result = err.decode(n, other, 'delete', **settings)
                        self.assertEqual(list(result), [pair])
                        self.assertIn(j, result[pair])

    def test_ambiguity(self):
        self.assertEqual(len(reader.experiment(8, 45, 117, 'flip', 6, short=True)['candidates']), 2)
        self.assertEqual(len(reader.experiment(8, 45, 117, 'flip', 6)['candidates']), 1)
        for size in (28, 100):
            word = fib_sensor.observe(5, 1, 1, size)[1:]
            self.assertEqual(set(err.decode(5, word, 'delete')), {(1, 1), (1, 2)})
            self.assertEqual(err.decode(5, word, 'delete', half=0), {(1, 1): list(range(6))})

    def test_graph(self):
        record = json.loads(reader.DATA.read_text(encoding='utf-8'))
        self.assertEqual(reader.study(1, product(range(2), repeat=2)), record[0])
        self.assertEqual(sum(row['checked'] for row in record), 273)
        model = reader.Reader(2)
        for v, neighbors in model.graph.items():
            self.assertEqual(len(neighbors), len(set(neighbors)))
            self.assertTrue(all(v in model.graph[w] for w in neighbors))
        for fault in (None, 0, 5, 10):
            q, result = model.run(3, 1, fault)
            self.assertEqual(result['pair'], (3, 1))
            self.assertEqual(result['alarm'], fault is not None)
            self.assertEqual(result['corrected'], '00001100001')
            self.assertEqual(result['received'], err.flip(result['corrected'], fault)
                             if fault is not None else result['corrected'])

    def test_independent_trace(self):
        def simulate(g, edges, rounds):
            names = tuple(g)
            index = {v: i for i, v in enumerate(names)}
            ports = tuple(tuple(index[u] for u in row) for row in g.values())
            initial = [(index[u], index[v]) for u, v in edges]
            final = []
            path = chaos.simulate(ports, initial, rounds, True, trace=rounds*len(initial),
                                  state_out=final)[2]
            return [(names[u], names[v]) for u, v in final], [
                (names[u], names[v], names[w], hit) for u, v, w, hit in path]

        m = reader.Reader(2)
        start = m.start(1, 3, 7)
        rounds = m.tick*m.size
        end, coupled = simulate(m.graph, start, rounds)
        original = m.source(start)
        solo, path = simulate(fibonacci.network(2)[0], original, rounds)
        self.assertEqual(m.source(end), solo)
        self.assertEqual(m.read(end)['pair'], (1, 3))
        # Include every port and hit flag, even within individual sweeps.
        observed = []
        for j in range(0, len(coupled), len(start)):
            observed.extend(m.source(coupled[j:j+len(start)]))
        self.assertEqual(observed, path)

    def test_bounds(self):
        for args in [(4, 1, 1, 'reader', 0), (2, 1, 1, 'known', None),
                     (2, 1, 1, 'delete', -1), (2, 1, 1, 'flip', 11), (0, 1, 1, 'flip', 0)]:
            with self.assertRaises(ValueError):
                reader.experiment(*args)
