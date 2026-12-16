from itertools import combinations, product
import json
import unittest

from experiments.paths import TRIALS
from experiments.observers import chaos
from experiments.observers import horizon
from experiments.observers import self_time as st


class SelfTimeTests(unittest.TestCase):
    def test_artifact_and_census(self):
        data = json.loads((TRIALS / 'self_time_trials.json').read_text())
        self.assertEqual(json.loads(json.dumps(st.trials())), data)
        self.assertEqual(sum(data["census"]["states"].values()), 78**3)
        self.assertEqual(sum(data["census"]["cycles"].values()), 3836)

    def test_one_bit_snapshot(self):
        p = st.protocol()
        self.assertEqual(len(set(p["snapshot"])), 5)
        self.assertEqual(len(set(zip(p["snapshot"], p["first"]))), 6)
        self.assertEqual(p["first_arrival"], [3]*6)
        self.assertTrue(p["neighbors"]["1"][1].startswith(p["neighbors"]["1"][3]))
        self.assertEqual(p["neighbors"]["4"][5], "")
        ports, starts = horizon.corner()
        path = chaos.simulate(ports, starts[5], 60, True, 180)[2]
        self.assertFalse(any(w == 1 for _, _, w, _ in path[:18]))
        self.assertEqual(p["carrier"][5], 168)

    def test_timing_independent_decoder(self):
        p = st.protocol()
        ports, starts = horizon.corner()
        case = p["assisted"]
        self.assertEqual(p["partitions"], 32)
        self.assertEqual(p["oracle_bound"], max(case["finished"]))
        self.assertEqual(max(case["finished"]), 16)
        self.assertEqual(max(p["alone"]["local_ready"]), 127)
        for j, state in enumerate(starts):
            path = chaos.simulate(ports, state, 60, True, 180)[2]
            # Change the delivery order, including delivery after all needed local bits.
            for delay in (1, 2, 6, 12, 19, 130):
                heard, sent, bit, arrival = "", "", None, None
                for tick, (_, v, _, hit) in enumerate(path, 1):
                    if v == 2:
                        sent += str(int(hit))
                        if len(sent) == 2:
                            arrival = tick+delay
                    if v == 1:
                        heard += str(int(hit))
                    if tick == arrival:
                        bit = int(sent[0] != sent[1])
                    answer = st.decide(case["code"], case["parity"], heard, bit)
                    if answer is not None:
                        break
                self.assertEqual(answer, j)
                self.assertEqual(tick, max(case["local_ready"][j], arrival))
                if delay == 1:
                    self.assertEqual(tick, case["finished"][j])
        for i, j in combinations(range(6), 2):
            for rule, bits in [(case, case["parity"]), (p["alone"], [0]*6)]:
                if bits[i] == bits[j]:
                    a, b = rule["code"][i], rule["code"][j]
                    self.assertFalse(a.startswith(b) or b.startswith(a))

    def test_full_orbits_against_fixed_queue_engine(self):
        ports, starts = horizon.corner()
        data = st.example()
        covered = set()
        for row in data["cycles"]+data["pair"]:
            initial = list(row["start"]) if "start" in row else starts[row["offsets"][0][0]]
            n = row["period"]
            trace = chaos.simulate(ports, initial, (n+2)//3, True, n)[2]
            word, ticks = st.local(trace, st.NODE, n)
            self.assertEqual((word, ticks), (row["bits"], row["ticks"]))
            self.assertEqual(sum(row["gaps"]), n)
            for i, offset in row["offsets"]:
                covered.add(i)
                self.assertEqual([(u, v) for u, v, _, _ in trace[offset:offset+3]], starts[i])
        self.assertEqual(covered, set(range(6)))

    def test_phase_and_counterexample(self):
        data = st.example()
        self.assertEqual(data["depth"], 94)
        self.assertEqual(data["distinct"], 5304)
        self.assertEqual(data["witness"]["word"], "0"*93)
        self.assertEqual([x[-1] for x in data["witness"]["cases"]], [4, 58])
        a, b = data["pair"]
        self.assertEqual(a["bits"], b["bits"])
        self.assertEqual(a["bits"], "100000000")
        self.assertEqual((a["gaps"][-1], b["gaps"][-1]), (7, 8))
        with self.assertRaises(ValueError):
            st.minimum_depth(data["pair"])

    def test_blind_learner_matches_direct_period_search(self):
        for bits in product("01", repeat=10):
            for n, (period, tick) in enumerate(st.learn(iter(bits)), 1):
                best = next(k for k in range(1, n+1) if bits[k:n] == bits[:n-k])
                self.assertEqual(period, best)
                self.assertEqual(tick, n >= 2*best and n % best == 0)

    def test_steady_ticks_have_equal_external_intervals(self):
        for cycle in st.example()["cycles"]:
            m = len(cycle["bits"])
            for offset in (0, 1, 202, m-1):
                rotated = cycle["bits"][offset:]+cycle["bits"][:offset]
                times = cycle["gaps"][offset:]+cycle["gaps"][:offset]
                marks = []
                elapsed = 0
                for n, ((period, tick), dt) in enumerate(zip(st.learn(rotated*4), times*4), 1):
                    if n >= 2*m:
                        self.assertEqual(period, m)
                        if tick:
                            marks.append(elapsed)
                    elapsed += dt
                self.assertEqual([b-a for a, b in zip(marks, marks[1:])], [74152, 74152])
