from itertools import combinations
import json
import unittest

from experiments.paths import TRIALS
from experiments.observers import boundary
from experiments.observers import chaos
from experiments.observers import horizon
from experiments.observers import observer_cover as cover


class HorizonTests(unittest.TestCase):
    def test_reproduce(self):
        data = json.loads((TRIALS / 'horizon_trials.json').read_text())
        self.assertEqual(horizon.trials(), data["trials"])
        self.assertEqual(json.loads(json.dumps(horizon.example())), data["example"])

    def test_one_pulse_forgets_the_order(self):
        ports, starts = horizon.solo()
        self.assertEqual([len(set(cover.measure(ports, starts, r))) for r in range(1, 5)],
                         [1, 2, 1, 2])
        ends = []
        for state in starts:
            end = []
            logs = chaos.simulate(ports, state, 3, True, state_out=end)[0]
            self.assertEqual(list(map(bytes, logs)), [b"\x00"]*3 + [b""]*24)
            ends.append(end)
        self.assertNotEqual(*ends)
        self.assertEqual(horizon.example()["solo"]["history"][2]["marked"], [0])

    def test_exterior_and_one_bit_of_memory(self):
        ports, starts = horizon.corner()
        self.assertEqual(len(starts), 6)
        self.assertEqual({(v, w) for v in range(3) for w in ports[v] if w >= 3},
                         {(1, 3), (2, 6)})
        first, second = [cover.measure(ports, starts, r) for r in (1, 2)]
        self.assertEqual(len({row[3:] for row in first}), 1)
        self.assertTrue(cover.verifies(second, [3, 6], 2))
        self.assertFalse(any(cover.verifies(second, [v], 1) for v in range(27)))
        fifth, sixth = [cover.measure(ports, starts, r) for r in (5, 6)]
        self.assertTrue(cover.verifies(fifth, [1], 1))
        self.assertFalse(any(cover.verifies(sixth, [v], 1) for v in range(27)))
        self.assertEqual(sixth[1][1], sixth[3][1])
        self.assertEqual(len({(len(a[1]) % 2, b[1]) for a, b in zip(fifth, sixth)}), 6)

    def test_all_subsets_and_independent_marker_check(self):
        ports, starts = horizon.corner()
        for r in range(1, 9):
            records = cover.measure(ports, starts, r)
            marked = []
            for state in starts:
                after = []
                prefix = chaos.simulate(ports, state, r-1, True, state_out=after)[0]
                suffix = chaos.simulate(ports, after, 1, True)[0]
                marked.append(tuple(zip(map(bytes, prefix), map(bytes, suffix))))
            frame = horizon.example()["corner"]["history"][r-1]
            self.assertEqual(frame["marked"], cover.minimum(marked))
            for k in range(len(starts)):
                for indices in combinations(range(1, len(starts)), k):
                    selection = [0, *indices]
                    subset = [records[i] for i in selection]
                    optimum = cover.minimum(subset)
                    chosen, _ = boundary.recursive_minimum(ports, [starts[i] for i in selection], r)
                    if optimum is None:
                        self.assertIsNone(chosen)
                    else:
                        self.assertEqual(len(chosen), len(optimum))
                        self.assertTrue(cover.verifies(subset, chosen, len(optimum)))

    def test_dense_queues_both_directions(self):
        ports = cover.network(9)
        base = [(row[i % len(row)], v) for i in range(12) for v, row in enumerate(ports)]
        control = list(horizon.traces(ports, base, 8))
        for lo, size in [(0, 1), (3, 3), (9, 9)]:
            block = set(range(lo, lo+size))
            for side in (block, set(range(27))-block):
                v = min(set(range(27))-side)
                for slot in (v, v+27*11):
                    alt = base.copy()
                    alt[slot] = next(u for u in ports[v] if u != base[slot][0]), v
                    horizon.check_trace(ports, base, alt, control, horizon.distances(ports, side))

    def test_invalid_horizon(self):
        ports, starts = horizon.solo()
        for rounds in (-1, 0, True, 1.5):
            with self.assertRaises(ValueError):
                boundary.recursive_minimum(ports, starts, rounds)
