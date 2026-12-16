import json
import unittest
from unittest.mock import patch

from experiments.paths import DATA_DIR, TRIALS
from experiments.observers import causal
from experiments.observers import chaos
from experiments.observers import collision_cycles


class CollisionTests(unittest.TestCase):
    def setUp(self):
        self.ports = causal.run(27, 0, "queue")["portOrder"]

    def test_fixed_queue_never_constructs_generator(self):
        with patch("random.Random", side_effect=AssertionError):
            a = chaos.experiment(rounds=4096)
            self.assertEqual(a, chaos.experiment(rounds=4096))
        self.assertEqual(84, a["free"]["period"])
        self.assertEqual(8, a["free"]["localPeriod"])
        self.assertEqual(None, a["scatter"]["period"])
        self.assertEqual(a["free"]["score"]["test"], a["free"]["score"]["wins"][-1])

    def test_first_return_and_local_word(self):
        pulses = chaos.initial(self.ports, "abc")
        for scatter, period, length in [(False, 12, 7), (True, 48754, 5503)]:
            logs, first, _, cycle, split = chaos.simulate(
                self.ports, pulses, 2*period, scatter, checkpoint=period)
            self.assertEqual(first, period)
            self.assertEqual(cycle, split)
            self.assertEqual(sum(cycle), period*3)
            self.assertEqual(length, chaos.local_period(logs[5], cycle[5]))
            for bits, cut in zip(logs, cycle):
                self.assertEqual(bits[:cut], bits[cut:])
            if not scatter:
                self.assertEqual(list(logs[5][:7]), [1,1,0,0,1,0,0])

    def test_reconstruct_every_move_backwards(self):
        for start in ("2", "abc"):
            for scatter in (False, True):
                initial = chaos.initial(self.ports, start)
                steps = len(initial)*100
                logs, _, path, _, _ = chaos.simulate(self.ports, initial, 100, scatter, steps)
                state = initial.copy()
                for u,v,w,hit in path:
                    self.assertEqual(state.pop(0), (u,v))
                    self.assertEqual(hit, any(b == v for _,b in state))
                    state.append((v,w))
                for _ in range(steps):
                    v,w = state.pop()
                    turn = -1 if scatter and any(b == v for _,b in state) else 1
                    row = self.ports[v]
                    u = row[(row.index(w)-turn) % len(row)]
                    state.insert(0,(u,v))
                self.assertEqual(state, initial)
                self.assertEqual(sum(map(len, logs)), steps)

    def test_future_does_not_change_forecast_table(self):
        bits = bytes([0,1,0,1,1,0,1]*67)
        a = chaos.score(bits + bytes(111), len(bits))
        b = chaos.score(bits + bytes([1])*111, len(bits))
        for key in ("lag", "rule", "majority"):
            self.assertEqual(a[key], b[key])
        self.assertEqual(a["lag"], 7)
        self.assertIsNone(chaos.score(bytes(31)))
        self.assertEqual(chaos.local_period(b"010101", 6), 2)
        self.assertIsNone(chaos.local_period(b"", 0))

    def test_fresh_extension_matches_archive(self):
        data = json.loads((TRIALS / 'chaos_trials.json').read_text())
        record = next(row for row in data["results"] if "extension" in row)
        observed = chaos.experiment(rounds=131072)["scatter"]
        self.assertEqual(observed["score"], record["extension"])
        self.assertEqual(observed["score"]["wins"][2], 23985)
        self.assertEqual(observed["score"]["train"], 45382)

    def test_validation_and_silent_node(self):
        for bad in (dict(node=0), dict(size=28), dict(rounds=1), dict(start="4"), dict(node=True)):
            with self.assertRaises(ValueError):
                chaos.experiment(**bad)
        result = chaos.experiment(node=27, start="abc", rounds=4096)
        self.assertEqual("", result["free"]["bits"])
        self.assertIsNone(result["free"]["score"])
        self.assertIsNone(result["free"]["localPeriod"])

    def test_exact_census_and_conditional_frequency(self):
        data = collision_cycles.census()
        self.assertEqual(data, json.loads((DATA_DIR / 'collision_cycles.json').read_text()))
        rows = data["byPeriod"]
        self.assertEqual(sum(r["period"]*r["cycles"] for r in rows), 78**3)
        self.assertEqual(data["abc"], dict(period=48754, departures=5503, hits=494))
        self.assertEqual(sum(r["departures"] for r in rows), 3*3*78**2)
        self.assertEqual(sum(r["hits"] for r in rows), 3*3*(78**2 - 75**2))
