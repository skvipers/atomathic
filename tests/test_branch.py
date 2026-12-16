from collections import Counter
from itertools import product
import json
import unittest

from experiments.logic import branch
from experiments.observers import chaos
from experiments.logic import replay
from experiments.logic import wake


class BranchTests(unittest.TestCase):
    def test_artifact_and_address_model(self):
        data = branch.example()
        self.assertEqual(data['rules'], json.loads(json.dumps(branch.rules())))
        self.assertEqual([r['stuck'] for r in data['rules']], [0, 32, 128, 288, 32, 128, 288, 512])
        for gated, key in [(False, 'plain'), (True, 'gated')]:
            g, starts = branch.network(gated)
            row = data[key]
            self.assertEqual(g, row['graph'])
            self.assertEqual(json.loads(json.dumps(starts)), row['starts'])
            for v, neighbors in g.items():
                self.assertEqual(len(set(neighbors)), len(neighbors))
                self.assertTrue(all(v in g[u] for u in neighbors))
            paths, gaps = Counter(), Counter()
            swaps = 0
            for words in product(replay.WORDS, repeat=3):
                for phases in wake.PHASES:
                    p, order, path = phases[0], branch.ORDER, []
                    while not path or (p, order) != (phases[0], branch.ORDER):
                        path.append(order[0])
                        nxt = branch.prediction(words, order, gated=gated, phase=p)
                        swaps += nxt[0] == order[2]
                        p, order = (p+row['stride']) % 3, nxt
                        self.assertLessEqual(len(path), 6)
                    paths[''.join('ABC'[j] for j in path)] += 1
                    gaps[str(branch.intervals(path) or 'never')] += 1
            self.assertEqual(paths, row['paths'])
            self.assertEqual(gaps, row['gaps'])
            self.assertEqual(row['controls'], sum(paths.values()))
            self.assertEqual(row['steps'], sum(len(k)*v for k, v in paths.items()))
            self.assertEqual(row['swaps'], swaps)
        self.assertEqual(data['plain']['gaps']['never'], 864)
        self.assertEqual(data['gated']['gaps'], {'3': 10368, '4': 3456})

    def test_independent_full_cycles(self):
        # Every triple of words, with phase samples rotated over the 27 possibilities.
        for gated in (False, True):
            g, starts = branch.network(gated)
            names = tuple(g)
            index = {v: i for i, v in enumerate(names)}
            ports = tuple(tuple(index[u] for u in row) for row in g.values())
            stride = 66+int(gated)
            for i, words in enumerate(product(replay.WORDS, repeat=3)):
                phases = wake.PHASES[i % 27]
                q = branch.encode(starts, words, phases)
                pulses = [(index[u], index[v]) for u, v in q]
                states, outputs = [], []
                order = (0, 1, 2)
                for n in range(6):
                    a, b, c = order
                    k = sum(x != words[a][0] for x in words[a][1:])
                    outputs.append((n*stride+(43, 24, 5)[phases[k]], 9+k, 'O'+str(k)))
                    swap = k == 0 and (not gated or phases[0] == 2)
                    order = (c, b, a) if swap else (b, c, a)
                    phases = tuple((p+stride) % 3 for p in phases)
                    states.append(branch.encode(starts, words, phases, order))
                    if states[-1] == q:
                        break
                rounds = stride*len(states)
                _, period, path, _, _ = chaos.simulate(ports, pulses, rounds, True, trace=12*rounds)
                self.assertEqual(period, rounds)
                actual = [(j//12+1, j % 12, names[w]) for j, (_, _, w, _) in enumerate(path)
                          if names[w].startswith('O')]
                self.assertEqual(actual, outputs)
                for n, state in enumerate(states, 1):
                    end = 12*n*stride
                    self.assertEqual([(names[v], names[w]) for _, v, w, _ in path[end-12:end]], state)

    def test_contacts_control_and_reverse(self):
        for gated in (False, True):
            g, starts = branch.network(gated)
            forward = branch.turn_table(g)
            back = branch.turn_table(g, reverse=True)
            mute = branch.turn_table(g, mute=True)
            for words, phases in product([('000', '001', '111'), ('111',)*3], wake.PHASES):
                q = branch.encode(starts, words, phases)
                for t in (1, 7, 18, 30, 55, 66+int(gated)):
                    end, out, hits = branch.run(forward, q, t)
                    self.assertEqual(branch.run(back, end, t, reverse=True)[0], q)
                control, events, _ = branch.run(mute, q, t)
                self.assertEqual(out, events)
                changed = not gated or phases[0] == 2
                self.assertEqual(len(hits), 12 if changed else 0)
                self.assertEqual(end != control, changed)
                self.assertEqual(end[9:], control[9:])
                self.assertEqual(end[:3], control[:3])
