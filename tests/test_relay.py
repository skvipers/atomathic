import json
import unittest

from experiments.observers import chaos
from experiments.observers import relay


class RelayTests(unittest.TestCase):
    def test_native_trace_and_controls(self):
        for size in (9, 27):
            ports, start = relay.network(size), relay.A + relay.B[size]
            self.assertEqual(len(ports), size)
            self.assertEqual(sum(len(row) == 2 for row in ports), 3)
            for u, row in enumerate(ports):
                for v in row:
                    self.assertIn(u, ports[v])
            steps = 40962 if size == 9 else 150000
            trace = chaos.simulate(ports, list(start), steps//6, True, trace=steps)[2]
            self.assertEqual([event[2:6] for event in relay.run(ports, start, steps)], trace)
            for cut in (0, relay.CUT[size]):
                state = relay.snapshot(ports, start, cut)
                events = list(relay.run(ports, start, cut+600, cut=cut))[cut:]
                for i in (0, 3):
                    independent = chaos.simulate(ports, list(state[i:i+3]), 100, True, trace=300)[2]
                    self.assertEqual([e[2:6] for e in events if i <= e[1] < i+3], independent)

    def test_launch(self):
        ports, start = relay.network(27), relay.A + relay.B[27]
        self.assertEqual(relay.isolated(ports, start[3:]), dict(period=146262, ticks=[]))
        for mode, target in [({}, 1), (dict(skip=4), 0)]:
            self.assertEqual(list(relay.run(ports, start, 4, **mode))[-1][2:5], (6, 2, target))
        marker = [64, 'B', 13, 14]
        for mode in ({}, dict(cut=30)):
            self.assertIn(marker, relay.trains(ports, start, 64, **mode))
        for mode in (dict(skip=4), dict(cut=0)):
            self.assertNotIn(marker, relay.trains(ports, start, 64, **mode))
        free = relay.snapshot(ports, start, 30)[3:]
        self.assertEqual(relay.isolated(ports, free),
                         dict(period=74152, ticks=[[16, 13, 14], [25445, 13, 12]]))
        for t in (4, 10, 24):
            b = relay.snapshot(ports, start, 30, skip=t)[3:]
            self.assertFalse(relay.isolated(ports, b)['ticks'])

    def test_role_exchange_with_original_simulator(self):
        ports, start = relay.network(9), relay.A + relay.B[9]
        self.assertEqual(relay.first_return(ports, start, 40962), 20481)
        _, period, trace, *_ = chaos.simulate(ports, list(start), 6827, True, trace=40962)
        self.assertEqual(period, 6827)
        self.assertEqual(trace[:20481], trace[20481:])
        state = list(start)
        for t, (u, v, w, hit) in enumerate(trace, 1):
            state[(t-1) % 6] = v, w
            if t == 20481:
                self.assertEqual(tuple(state), relay.B[9] + relay.A)
        self.assertEqual(tuple(state), start)
        ticks = relay.trains(ports, start, 40962)
        self.assertEqual([(t, tag) for t, tag, v, w in ticks if (v, w) == (0, 2)],
                         [(1, 'A'), (15234, 'AB'), (20482, 'B'), (35715, 'AB')])
        self.assertNotIn([20482, 'B', 0, 2], relay.trains(ports, start, 20482, skip=78))
        self.assertEqual(relay.isolated(ports, start[3:]), dict(period=27, ticks=[]))
        free = relay.isolated(ports, relay.snapshot(ports, start, 78)[3:])
        self.assertEqual((free['period'], free['ticks'][0]), (9912, [1370, 0, 2]))
        b = relay.snapshot(ports, start, 78, skip=78)[3:]
        self.assertEqual(relay.isolated(ports, b), dict(period=27, ticks=[]))

    def test_published_results(self):
        results = [relay.study(n) for n in (27, 9)]
        self.assertEqual(json.loads(json.dumps(results)), relay.example())

    def test_local_observer(self):
        ports, start = relay.network(9), relay.A + relay.B[9]
        reader = relay.reader(ports, start, 20481)
        self.assertEqual(reader['pattern'], '0100000111')
        self.assertEqual(reader['previous'], [2, 2586, 10675])
        word = reader['history']
        marks = []
        for t, _, _, v, _, hit, _ in relay.run(ports, start, 40962):
            if v == 0:
                word = word[1:] + str(int(hit)) if len(word) == 10 else word + str(int(hit))
                if word == reader['pattern']:
                    marks.append(t)
        self.assertEqual(marks, [2, 20483])
