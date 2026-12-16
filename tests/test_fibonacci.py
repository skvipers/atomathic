from itertools import product
import json
import unittest

from experiments.logic import branch
from experiments.observers import chaos
from experiments.logic import fibonacci as f
from experiments.logic import fibonacci_check as check
from experiments.logic import fib_sensor


class FibonacciTests(unittest.TestCase):
    def test_graph(self):
        for bits in (1, 2, 8):
            graph, _ = f.network(bits)
            self.assertEqual(len(graph), 1272*bits)
            for v, neighbors in graph.items():
                self.assertEqual(len(set(neighbors)), len(neighbors))
                self.assertLessEqual(len(neighbors), 26)
                for u in neighbors:
                    self.assertIn(v, graph[u])
                    self.assertLessEqual(abs(int(u.split(':')[0])-int(v.split(':')[0])), 1)

    def test_all_columns(self):
        local = f.transitions()
        for a, b, c in product(range(2), repeat=3):
            u, v = a ^ c, b ^ c
            carry, digit = divmod(a+b+c, 2)
            self.assertEqual(local[a, b, 2*c], (u, v, 2*carry))
            self.assertEqual(local[u, v, 4+2*carry], (b, digit, 4+2*c))

    def test_independent_simulator_and_inverse(self):
        bits = 4
        graph, edges = f.network(bits)
        names = tuple(graph)
        ids = {v: i for i, v in enumerate(names)}
        ports = tuple(tuple(ids[u] for u in row) for row in graph.values())
        start = f.encode(edges, 15, 13)
        pulses = [(ids[u], ids[v]) for u, v in start]
        end = []
        chaos.simulate(ports, pulses, 2*bits*f.STRIDE, True, state_out=end)
        actual = [(names[u], names[v]) for u, v in end]
        self.assertEqual(actual, f.encode(edges, 13, 12))
        machine = f.Circuit(bits)
        self.assertEqual(machine.advance(actual, 2*bits, reverse=True), start)
        for t in (1, 17, 91, 150, 429):
            q = branch.run(machine.forward, start, t)[0]
            self.assertEqual(branch.run(machine.reverse, q, t, reverse=True)[0], start)

    def test_observer_and_half(self):
        data = f.experiment(5, 1, 1)
        self.assertEqual(data['observers'], [3, 6, 12, 24, 48])
        self.assertEqual(data['rows'][240], (17, 17, 0, 0))
        self.assertEqual(data['rows'][480], (1, 1, 0, 0))
        self.assertEqual(f.experiment(8, 2, 2)['period'], 192)
        self.assertEqual(f.experiment(8, 0, 0)['period'], 1)
        self.assertTrue(check.observe(2, check.one_addition(2, 1, 1), 1))
        self.assertEqual(check.verify(5)['cycles'], 32)

    def test_record_and_direct(self):
        data = json.loads(f.DATA.read_text(encoding='utf-8'))
        self.assertEqual(check.direct(3, True), data['direct'][2])
        for row in data['orbits']:
            bits = row['width']
            self.assertEqual(row['pairs'], 4**bits)
            self.assertEqual(row['cycles'], 2**bits)
            self.assertEqual(row['periods'], {'1': 1, **{str(3 << j): 1 << j for j in range(bits)}})

    def test_validation(self):
        for args in [(0, 0, 0), (9, 0, 0), (3, -1, 0), (3, 0, 8), (2, True, 0), (3, 1, 1.5)]:
            with self.assertRaises(ValueError):
                f.experiment(*args)

    def test_sensor_minimum(self):
        data = json.loads(f.DATA.read_text(encoding='utf-8'))
        self.assertEqual([row['minimum'] for row in data['sensor']], [2, 5, 8, 10, 14, 18, 20, 24])
        for row in data['sensor']:
            first, second = row['signals']
            self.assertEqual(first[:-1], second[:-1])
            self.assertNotEqual(first[-1], second[-1])
            for pair, signal in zip(row['pairs'], row['signals']):
                sensor = f.experiment(row['bits'], *pair)['sensor']
                self.assertEqual(list(sensor['decoded']), pair)
                self.assertTrue(sensor['signal'].startswith(signal))

    def test_reconstruct_large_registers(self):
        for bits in (1, 3, 5, 8, 32, 128, 512):
            mask = (1 << bits)-1
            for pair in [(mask, mask), (0, 0), (mask//3, mask//7), (0, mask)]:
                word = fib_sensor.observe(bits, *pair, fib_sensor.bound(bits))
                self.assertEqual(fib_sensor.decode(bits, word), pair)
                with self.assertRaises(ValueError):
                    fib_sensor.decode(bits, word+str(1-int(fib_sensor.observe(bits, *pair, len(word)+1)[-1])))
        with self.assertRaises(ValueError):
            fib_sensor.decode(8, '0'*23)
