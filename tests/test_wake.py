from itertools import permutations, product
import json
import unittest

from experiments.observers import packet_clock
from experiments.logic import readout
from experiments.logic import wake


class WakeTests(unittest.TestCase):
    def test_artifact_and_wiring(self):
        for ports in (wake.PORTS, wake.branch()):
            for v, row in enumerate(ports):
                self.assertEqual(len(row), len(set(row)))
                for u in row:
                    self.assertIn(v, ports[u])
        data = wake.example()
        self.assertEqual(data, json.loads(json.dumps(wake.study())))
        self.assertEqual([data[k] for k in ('triples', 'short', 'feedback')], [216, 189, 72])
        self.assertEqual({key: e['step'] for key, e in data['earliest'].items()},
                         {'1R': 102, '2R': 128, '3R': 154, '3Z': 154})

    def test_read_window(self):
        for bits in readout.WORDS:
            value = readout.assembly.read(readout.baseline(bits)[-1])
            for slots in permutations(wake.SLOTS):
                f = readout.run(bits, order=slots)
                for k, node in enumerate((1, 2)):
                    count = sum(u == node for u, _ in wake.departures(f))
                    self.assertEqual(count, sum(v == node for _, v in f[36]))
                    self.assertEqual(count == 2, bool(value & (1 << k)))
        rows = wake.example()['readings']
        self.assertEqual(sum(r['late'] == r['value'] % 2 for r in rows), 31)
        self.assertEqual([r['destination'] for r in wake.controls()], [3, 3, 3, 18])
        self.assertEqual([r['late'] for r in wake.controls()], [1, 1, 1, 0])
        for ignore, expected in ((None, 'S'), (1, 'AB')):
            q = readout.run((1, 1, 0), ignore=ignore)[53]
            self.assertEqual(''.join(readout.NAMES[i] for i, (_, v) in enumerate(q)
                                     if v == 8), expected)

    def test_independent_queue(self):
        for m in range(4):
            for bits in product("01", repeat=m):
                word = ''.join(bits)
                for phases in wake.PHASES:
                    q = wake.initial(word, phases)
                    n = len(q)
                    exits = []
                    for j, event in enumerate(wake.trace(word, phases, 25)):
                        u, v = q.pop(0)
                        hit = any(x == v for _, x in q)
                        w = packet_clock.turn(wake.PORTS, u, v, hit)
                        self.assertEqual((u, v, w, hit), event)
                        q.append((v, w))
                        if wake.NAMES[w].startswith("O"):
                            exits.append((j//n+1, j % n-m, wake.NAMES[w]))
                    if m < 3:
                        self.assertFalse(exits)
                    else:
                        value = sum(b != bits[0] for b in bits[1:])
                        self.assertEqual(exits, [((11, 10, 8)[phases[value]], value, f'O{value}')])

    def test_no_interactions(self):
        for m in range(4):
            for bits in product('01', repeat=m):
                for phases in wake.PHASES:
                    events = wake.trace(''.join(bits), phases, scatter=False)
                    self.assertFalse(any(wake.NAMES[w].startswith('O') for _, _, w, _ in events))

    def test_first_feedback(self):
        for bits in readout.WORDS:
            word = ''.join(map(str, bits))
            k = readout.assembly.read(readout.baseline(bits)[-1])
            bare = wake.trace(word, ())
            self.assertEqual(wake.NAMES[bare[21][2]], wake.ring(k, 0))
            for phases in wake.PHASES:
                self.assertEqual(wake.trial(word, phases, bare), 25 if phases[k] == 1 else None)

    def test_return_distance(self):
        for length, sweeps in wake.example()['lengths'].items():
            self.assertEqual(sweeps, [2*int(length)+8]*3)
        with self.assertRaises(ValueError):
            wake.network(0)

    def test_identical_local_history(self):
        phases = (2, 0, 0)
        true = wake.trace('', phases, 18) + wake.trace('000', phases, 8)
        false = wake.trace('0', phases, 26)

        def local(events):
            # A node sees arriving edges and its own turns, never the global slot.
            log = []
            for u, v, w, hit in events:
                a, b, c = (wake.NAMES[i] for i in (u, v, w))
                if b.startswith('R0.'):
                    log.append(('out', a, b, c, hit))
                if c.startswith('R0.'):
                    log.append(('in', b, c))
            return log

        self.assertEqual(local(true), local(false))
        self.assertEqual(local(true)[-1], ('out', 'R0.2', 'R0.0', 'O0', True))
        for events, expected in ((true, ('P00', True)), (false, ('ZY0', False))):
            self.assertEqual([(wake.NAMES[u], hit) for u, _, w, hit in events
                              if wake.NAMES[w] == 'Q000'], [expected])
