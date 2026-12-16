from itertools import product
import json
import unittest

from experiments.observers import chaos
from experiments.observers import horizon
from experiments.observers import observer_cover
from experiments.observers import packet_clock as pc


class PacketTests(unittest.TestCase):
    def test_exact_census(self):
        ports, starts = horizon.corner()
        data = json.loads(pc.DATA.read_text(encoding="utf-8"))
        self.assertEqual(pc.census(ports), data["census"])
        self.assertEqual(data["census"]["marked_states"], 3*74152)
        self.assertEqual([x["delay"] for x in data["census"]["perturbations"]],
                         [None, 66981, None])
        self.assertEqual([pc.analyze(ports, s) for s in starts], data["orbits"])

    def test_detector_including_overlaps(self):
        for pattern in ("100011", "1000011", "11001"):
            for raw in product("01", repeat=11):
                word = "".join(raw)
                output = list(pc.detect(word, pattern))
                self.assertEqual([flag for _, flag in output],
                                 [word[:j].endswith(pattern) for j in range(1, len(word)+1)])
                self.assertTrue(all(0 <= s < len(pattern) for s, _ in output))

    def test_from_three_corners(self):
        data = pc.example()
        starts = data["census"]["separated"]
        self.assertEqual(len(starts), 12)
        self.assertEqual(sorted(row["delay"] for row in starts), sorted([5685, 20391, 51549, 51987]*3))
        markers = pc.packets(data["ports"])
        for row in starts:
            q = tuple(map(tuple, row["start"]))
            self.assertEqual({v for _, v in q}, {0, 13, 26})
            for _ in range(row["delay"]):
                if markers.get(q) == 1:
                    self.fail("An earlier tick was missed")
                q = pc.forward(data["ports"], q)
            self.assertEqual(markers[q], 1)
            self.assertEqual(q[0][1], row["corner"])

    def test_physical_markers_and_binary_readouts(self):
        ports, starts = horizon.corner()
        for state, result in zip(starts, pc.example()["orbits"]):
            n = result["period"]
            path = chaos.simulate(ports, state, (n+2)//3, True, n)[2]
            # Read the physical train from consecutive moves, independent of stored inputs.
            extended = path+path[:2]
            trains = []
            for i, (_, v, w, hit) in enumerate(path):
                if len(ports[v]) == 2 and all(r[1:3] == (v, w) for r in extended[i:i+3]):
                    trains.append(i+1)
                    self.assertEqual([r[3] for r in extended[i:i+3]], [True, True, False])
            self.assertEqual(trains, [e["move"] for e in result["marks"]])
            self.assertEqual(len(result["node2"]), 1)
            self.assertEqual(result["shortest"], ["11001"])
            self.assertEqual(result["suffix_counts"], [297, 5, 5, 5, 5, 1])
            self.assertEqual(result["machine"], [next(e["move"]+1 for e in result["marks"]
                                                     if e["direction"] == 1)])

    def test_rotation_and_symmetry(self):
        for n in (27, 81, 243, 729):
            ports = observer_cover.network(n//3)
            rot = [pc.rotate(v, n) for v in range(n)]
            self.assertEqual([rot[rot[rot[v]]] for v in range(n)], list(range(n)))
            for v, row in enumerate(ports):
                for u, hit in product(row, (False, True)):
                    self.assertEqual(rot[pc.turn(ports, u, v, hit)],
                                     pc.turn(ports, rot[u], rot[v], hit))
            eligible = pc.packets(ports)
            self.assertEqual(sorted(eligible.values()), [-1]*3+[1]*3)
            for q, sign in eligible.items():
                self.assertEqual(eligible[tuple((rot[u], rot[v]) for u, v in q)], sign)

    def test_large_periods_and_web_frames(self):
        saved = json.loads(pc.DATA.read_text(encoding="utf-8"))["sizes"]
        for data, expected in zip(pc.example()["sizes"], saved, strict=True):
            n, sign = data["size"], data["direction"]
            ports = observer_cover.network(n//3)
            # Rerun the whole orbit, even the 103 million step one.
            self.assertEqual(pc.survey(n, sign), expected)
            self.assertEqual(data["gap"]*len(data["events"]), data["period"])
            for event in data["events"]:
                frames = event["frames"]
                self.assertEqual(pc.packets(ports)[frames[6]], sign)
                self.assertEqual(len(frames), 19)
                path = chaos.simulate(ports, list(frames[0]), 6, True, 18)[2]
                for i, (u, v, w, hit) in enumerate(path):
                    self.assertEqual(frames[i][0], (u, v))
                    self.assertEqual(frames[i+1][-1], (v, w))
                    self.assertEqual(pc.backward(ports, frames[i+1]), frames[i])
                self.assertEqual([x[1:3] for x in path[6:9]],
                                 [(event["corner"], event["destination"])]*3)
