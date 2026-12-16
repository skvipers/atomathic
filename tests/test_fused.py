from collections import Counter
from itertools import product
import json
import unittest

from experiments.logic import branch
from experiments.observers import chaos
from experiments.logic import fused as f
from experiments.logic import replay
from experiments.logic import rewrite
from experiments.logic import wake


class FusedTests(unittest.TestCase):
    def test_graph_and_counts(self):
        for name, gated in [('plain', False), ('gated', True)]:
            data = f.example()[name]
            g, starts = f.network(gated)
            self.assertEqual(g, data['graph'])
            self.assertEqual(json.loads(json.dumps(starts)), data['starts'])
            for v, row in g.items():
                self.assertEqual(len(row), len(set(row)))
                self.assertTrue(all(v in g[u] for u in row))
            self.assertEqual(data['checked'], 512*6*27)
            self.assertEqual(data['swaps'], 6912 if gated else 20736)
            self.assertEqual(data['controls'], 512*3*27)
            self.assertEqual(data['inversions'], 512*27)
            for k, v in json.loads(json.dumps(f.statistics(gated))).items():
                self.assertEqual(data[k], v)
        self.assertEqual(f.example()['plain']['periods'], {'174': 464, '18': 48})
        self.assertEqual(f.example()['plain']['gaps'], {'5': 464, '4': 48})
        self.assertEqual(f.example()['gated']['gaps'], {'4': 1536})

    def test_independent_simulator(self):
        for gated in (False, True):
            g, starts = f.network(gated)
            names = tuple(g)
            index = {v: i for i, v in enumerate(names)}
            ports = tuple(tuple(index[u] for u in row) for row in g.values())
            stride = 75+gated
            # Include every distinct period and several phase offsets.
            samples = {}
            for words, phase in product(f.WORDS, range(3)):
                n = len(f.cycle(words, gated, phase))
                samples.setdefault((n, phase), words)
            for (n, phase), words in samples.items():
                phases = (phase, (phase+1) % 3, (phase+2) % 3)
                q = branch.encode(starts, words, phases)
                pulses = [(index[u], index[v]) for u, v in q]
                _, period, path, _, _ = chaos.simulate(ports, pulses, n*stride, True,
                                                        trace=12*n*stride)
                self.assertEqual(period, n*stride)
                order = (0, 1, 2)
                for i in range(n):
                    a, b, c = order
                    k = sum(bit != words[a][0] for bit in words[a][1:])
                    if k == 0 and (not gated or phases[0] == 2):
                        b, c = c, b
                    words = tuple(f"{int(w,2) ^ (4 >> k):03b}" if j == b else w
                                  for j, w in enumerate(words))
                    order = (b, c, a)
                    phases = tuple((p+stride) % 3 for p in phases)
                    end = 12*stride*(i+1)
                    actual = [(names[v], names[w]) for _, v, w, _ in path[end-12:end]]
                    self.assertEqual(actual, branch.encode(starts, words, phases, order))
                    signals = [(j%12, names[w]) for j, (_, _, w, _) in
                               enumerate(path[end-12*stride:end]) if names[w].startswith('O')]
                    self.assertEqual(signals, [(9+k, f'O{k}')])

    def test_controls_and_reverse(self):
        words = ('000', '001', '111')
        g, starts = f.network()
        forward, back = branch.turn_table(g), branch.turn_table(g, reverse=True)
        for phases in wake.PHASES:
            q = branch.encode(starts, words, phases)
            for t in (8, 21, 33, 65, 75, 120):
                end = branch.run(forward, q, t)[0]
                self.assertEqual(branch.run(back, end, t, reverse=True)[0], q)
            for disabled, expected, order in [
                ((), ('000', '001', '011'), (2, 1, 0)),
                (f.SWITCH, ('000', '101', '111'), (1, 2, 0)),
                (f.WRITE, words, (2, 1, 0)),
                (f.STATIONS, words, (1, 2, 0))
            ]:
                table = branch.turn_table(g, muted_nodes=disabled)
                end, signals, _ = branch.run(table, q, 75)
                self.assertEqual(end, branch.encode(starts, expected, phases, order))
                self.assertEqual(signals, [((49, 27, 5)[phases[0]], 9, 'O0')])

    def test_observer(self):
        data = f.observer()
        self.assertEqual(data, f.example()['observer'])
        self.assertEqual(data['windows'][-2]['ambiguous'], {'111010111': ['0', '2']})
        self.assertEqual(data['windows'][-1]['width'], 10)
        self.assertEqual(sorted(map(len, data['streams'])), [6, 58])
        counts = Counter()
        for words in f.WORDS:
            cycle = f.cycle(words)
            text = ''.join(str(replay.value(w[o[0]])) for w, o, _ in cycle)
            counts[text[:10]] += 1
            self.assertEqual(data['forecast'][text[:10]], text[10])
            def reduce(row):
                return tuple(int(rewrite.reduce_word(w), 2) for w in row)
            nxt, order, _ = cycle[1]
            self.assertEqual(f.reduced_step(reduce(words)), reduce([nxt[i] for i in order]))
        self.assertEqual(Counter(counts.values()), {8: 64})
