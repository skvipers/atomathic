from itertools import permutations, product
import json
import unittest

from experiments.observers import chaos
from experiments.logic import readout as r


def trace(ports, q, count):
    # Independent simulation using the original occupancy counters.
    state = list(q)
    frames = [tuple(q)]
    path = chaos.simulate(ports, state, (count+len(q)-1)//len(q), True, trace=count)[2]
    for i, (u, v, w, hit) in enumerate(path):
        state[i % len(q)] = v, w
        frames.append(tuple(state))
    return frames


class ReadoutTests(unittest.TestCase):
    def test_data(self):
        data = r.example()
        self.assertEqual(data, json.loads(json.dumps(r.study())))
        self.assertEqual(sum(x['tried'] for x in data['attempts']), 14424)
        self.assertFalse(any(x['accepted'] for x in data['attempts']))
        for v, row in enumerate(r.EXT):
            for u in row:
                self.assertIn(v, r.EXT[u])

    def test_local_online_detector(self):
        # Warm up on repeated cycles, then score one period at every vertex.
        data = r.example()['detector']
        self.assertEqual([data[m]['width'] for m in ['busy', 'port']], [29, 19])
        for mode in ('busy', 'port'):
            self.assertEqual(data[mode]['shorter'], 1)
        marked = {r.baseline(bits)[-1] for bits in r.WORDS}
        seen = set()
        for q in product(r.assembly.EDGES, repeat=3):
            if q in seen:
                continue
            states = list(r.packet.cycle(r.P, q))
            seen.update(states)
            for mode in ('busy', 'port'):
                suffixes = [tuple(row['suffix'] for row in data[mode]['patterns']
                                  if row['node'] == v) for v in range(9)]
                history = ['']*9
                # A vertex may have as little as one arrival per cycle.
                for _ in range(data[mode]['width']+1):
                    for a, b, (u, v) in states:
                        digit = int(v in (a[1], b[1])) if mode == 'busy' else r.P[v].index(u)
                        history[v] = (history[v]+str(digit))[-data[mode]['width']:]
                        if _ == data[mode]['width']:
                            self.assertEqual(history[v].endswith(suffixes[v]), (a, b, (u, v)) in marked)
        self.assertEqual(len(seen), 13824)

    def test_untouched_until_readout(self):
        for bits in r.WORDS:
            ref = trace(r.P, r.start(bits), 22)
            frames = trace(r.EXT, r.boot(bits), 53)
            self.assertEqual(frames, r.run(bits))
            j = 0
            for i, frame in enumerate(frames[:37]):
                if i and r.NAMES[(i-1)%5] in 'ABC':
                    j += 1
                self.assertEqual((frame[0], frame[2], frame[3]), ref[j])
            self.assertEqual(j, 22)
            v = (bits[1]^bits[0])+(bits[2]^bits[0])
            self.assertEqual(r.result(frames), [v//2, v%2, int(not v)])
            self.assertEqual(frames[37][1] == (2, 6), v == 2)

    def test_cold_start(self):
        marked = {r.baseline(bits)[-1] for bits in r.WORDS}
        seen = set()
        starts = set(map(r.start, r.WORDS))
        for start in list(starts)+list(product(r.assembly.EDGES, repeat=3)):
            if start in seen and start not in starts:
                continue
            path = list(r.packet.cycle(r.P, start))
            seen.update(path)
            registers = [0]*3
            for i in range(len(path)+21):
                registers[i%3], tick = r.shift(registers[i%3], path[i % len(path)])
                self.assertEqual(tick, i >= 21 and path[(i+1) % len(path)] in marked)
        self.assertEqual(r.example()['detector']['binary_false'], 32)
        self.assertEqual(r.example()['detector']['tag_errors'], 0)

    def test_reading_controls(self):
        rows = r.example()['trials']
        self.assertEqual([row['ignoreHigh'][0] for row in rows], [0]*8)
        self.assertEqual([row['ignoreLow'][1] for row in rows], [0,0,0,0,0,0,1,0])
        complete = 0
        for row in rows:
            bits = row['bits']
            frames = r.run(bits)
            for order in permutations((0, 2, 3)):
                # The next head is K. Resume in moving order after the intervention.
                q = list(frames[36])
                q[0], q[2], q[3] = [q[i] for i in order]
                more = trace(r.EXT, q[1:]+q[:1], 17)
                self.assertEqual(more[1][0] == (2, 6), row['value'] == 2)
                out = r.result(frames[:36]+more)
                self.assertEqual(out, r.result(r.run(bits, order=order)))
                complete += out == row['result']
        self.assertEqual(complete, 19)
