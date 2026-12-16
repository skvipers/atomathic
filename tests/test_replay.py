from itertools import product
import json
import unittest

from experiments.observers import chaos
from experiments.logic import replay
from experiments.logic import wake


class ReplayTests(unittest.TestCase):
    def test_artifact(self):
        data = replay.example()
        self.assertEqual(data, json.loads(json.dumps(replay.study())))
        self.assertEqual(len(data['cells']), 64)
        self.assertTrue(all(c['passed'] == 27 for c in data['cells']))
        self.assertEqual([d['gap'] for d in data['delays'] if d['ordered'] == 1728],
                         [*range(19, 42), 44, 45])
        for old in data['old']:
            self.assertEqual((old['passed'], old['same'], old['ready']), (1080, 0, 0))

    def test_wiring(self):
        for size in (1, 2, 3, 8):
            graph, starts = replay.loop(size)
            self.assertEqual(len(starts), size)
            for v, row in graph.items():
                self.assertEqual(len(set(row)), len(row))
                for u in row:
                    self.assertIn(v, graph[u])
        with self.assertRaises(ValueError):
            replay.loop(0)

    def test_independent_simulator(self):
        graph, starts = replay.loop()
        names = tuple(graph)
        idx = {v: i for i, v in enumerate(names)}
        ports = tuple(tuple(idx[u] for u in row) for row in graph.values())
        for first, second, phases in product(replay.WORDS, replay.WORDS, wake.PHASES):
            q = replay.initial(starts, (first, second), phases)
            pulses = [(idx[u], idx[v]) for u, v in q]
            end = []
            _, period, path, _, _ = chaos.simulate(ports, pulses, 60, True, trace=540, state_out=end)
            self.assertEqual(end, pulses)
            self.assertEqual(period, 60)
            out = [(j//9+1, j % 9, names[w]) for j, (_, _, w, _) in enumerate(path)
                   if names[w].startswith('O')]
            expected = []
            for slot, word in enumerate((first, second)):
                k = (int(word[0]) ^ int(word[1])) + (int(word[0]) ^ int(word[2]))
                t = 30*slot + (19, 12, 5)[phases[k]]
                expected.append((t, 6+k, 'O'+str(k)))
                # Three sweeps after release, the same labelled probe is back in phase.
                _, u, v, hit = path[(t+2)*9+6+k]
                self.assertTrue(hit)
                self.assertEqual((names[u], names[v]), (wake.ring(k, 0), wake.ring(k, 1)))
            self.assertEqual(out, expected)

    def test_longer_programs(self):
        for words in [('000',), ('101', '101', '101'), replay.WORDS]:
            graph, starts = replay.loop(len(words))
            for phases in wake.PHASES:
                q = replay.initial(starts, words, phases)
                for _ in range(3):
                    end, outputs, ready = replay.run(graph, q, len(words)*30)
                    self.assertEqual(end, q)
                    self.assertTrue(all(ready))
                    self.assertEqual(outputs, [replay.answer(w, phases, 30*j)
                                               for j, w in enumerate(words)])
                    q = end

    def test_collision_at_65(self):
        g, starts = replay.loop()
        word = ['000']
        first = replay.initial(starts[:1], word, (0, 0, 0))
        second = replay.initial(starts[:1], word, ())
        for gap in (41, 42, 44):
            before, _, _ = replay.run(g, first, gap)
            state = before[:3]+second+before[3:]
            end, out, _ = replay.run(g, state, 60)
            self.assertEqual(end == state, gap != 42)
            if gap == 42:
                q, _, _ = replay.run(g, state, 65-gap)
                self.assertEqual(q[0], ('T000', 'R0.0'))
                self.assertEqual(q[3], ('R0.0', 'E0002'))
                self.assertEqual(out[1], (25, 0, 'O0'))
