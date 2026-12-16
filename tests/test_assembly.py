import json
from itertools import product
import unittest

from experiments.logic import assembly as a
from experiments.observers import chaos
from experiments.observers import relay


def original(q, rounds, scatter=True):
    state = []
    chaos.simulate(a.PORTS, list(q), rounds, scatter, state_out=state)
    return tuple(state)


class AssemblyTests(unittest.TestCase):
    def test_tables(self):
        for n in (2, 3, 4):
            space = a.Space(n)
            for s in range(0, space.total, max(1, space.total//1000)):
                q = a.decode(s, n)
                self.assertEqual(a.encode(q), s)
                self.assertEqual(a.decode(space.step[s], n), original(q, 1))
                self.assertEqual(space.inputs[space.ctx[s]],
                                 tuple(a.encode(a.write(q, *bits)) for bits in a.BITS))

    def test_published_results(self):
        result = a.example()
        self.assertEqual(json.loads(json.dumps(a.study())), result)
        for group in result['census']:
            for row in group['control']['rows']:
                self.assertEqual((row['nor'], row['xor'], row['half']), (0, 0, 0))
            for row in group['native']['rows']:
                self.assertEqual(row['infinite'], 0)
                self.assertLessEqual(len(row['repeats']), 1)
        self.assertEqual(result['full']['joint'], 80370)
        self.assertEqual(result['full']['twice'], 0)
        self.assertEqual(result['full']['reachable'], 426)

    def test_two_pulse_ready(self):
        result = a.example()
        self.assertEqual(original(a.SEED, 10), a.READY)
        for bits, row in zip(a.BITS, result['cases'], strict=True):
            state = a.write(a.READY, *bits)
            self.assertEqual(a.read(original(state, 12)), sum(bits))
            self.assertEqual(a.read(original(state, 12, False)), 0)
            self.assertEqual(original(state, result['wait']), state)
            self.assertGreater(row['returns'][1], 24)
            for t in row['returns']:
                q = a.trace(state, t)[-1]
                self.assertTrue(all(v == 8 for u, v in q))
        self.assertEqual(result['wait'], 13395)

    def test_natural_stream(self):
        # Independent simulation by fixed slots. Rotate only to inspect the head.
        data = a.example()['natural']
        size = data['period']
        path = chaos.simulate(a.PORTS, list(relay.A), (size+24)//3, True, trace=size+22)[2]
        q = list(relay.A)
        snapshots = []
        for t, (u, v, w, hit) in enumerate(path):
            i = t % 3
            snapshots.append(q[i:]+q[:i])
            self.assertEqual(q[i], (u, v))
            q[i] = v, w
        self.assertEqual(snapshots[0], snapshots[size])
        self.assertEqual(len(set(map(tuple, snapshots[:size]))), size)
        events = data['events']
        self.assertEqual([r['t'] for r in events],
                         [t for t, s in enumerate(snapshots[:size]) if s[0][1] == s[1][1] == 4])
        self.assertEqual(sum(not r['correct'] for r in events), 40)
        good = []
        for r in events:
            t = r['t']
            self.assertEqual(r['value'], a.read(snapshots[t+21]))
            prev = snapshots[(t-1) % size]
            self.assertEqual(r['match'], all(v == 4 for u, v in prev) and prev[0][0] == 3)
            if r['match']:
                good.append(tuple(r['bits']))
                self.assertTrue(r['correct'])
        self.assertCountEqual(good, a.BITS)

    def test_local_words(self):
        rows = a.example()['natural']['words']
        self.assertEqual(len(rows), 8)
        for (ref, x, y), r in zip(product(range(2), repeat=3), rows, strict=True):
            q = [(a.PORTS[4][b], 4) for b in (ref, x, y)]
            path = chaos.simulate(a.PORTS, q, 8, True, trace=22)[2]
            for i, (_, v, w, _) in enumerate(path):
                q[i % 3] = v, w
            self.assertEqual(a.read(q), (x ^ ref)+(y ^ ref))
            self.assertEqual(a.read(q), r['value'])
            self.assertEqual(r['t'] is None, (ref, x, y) == (1, 0, 1))
