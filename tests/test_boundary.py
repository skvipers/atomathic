from itertools import combinations
import json
import unittest

from experiments.paths import TRIALS
from experiments.observers import boundary
from experiments.observers import observer_cover as cover


class BoundaryTests(unittest.TestCase):
    def test_trials(self):
        saved = json.loads((TRIALS / 'boundary_trials.json').read_text())
        self.assertEqual(saved["graphs"], boundary.graph_trials())
        self.assertEqual(saved["single"], boundary.single_trials())
        self.assertEqual(sum(r["graphs"] for r in saved["graphs"]), 1099)

    def test_web_examples(self):
        cases = boundary.examples()
        for key, optimum in dict(single=8, double=6, switch=6, cascade=1).items():
            data = cases[key]
            records = cover.measure(data["ports"], data["starts"])
            self.assertTrue(cover.verifies(records, data["solution"], optimum))
            for nodes in combinations(data["nodes"], optimum-1):
                self.assertFalse(cover.verifies(records, nodes, optimum-1))
            for state in data["starts"][1:]:
                self.assertEqual([v for _, v in state], [v for _, v in data["starts"][0]])
                self.assertEqual(sum(x != y for x, y in zip(state, data["starts"][0])),
                                 2 if key == "double" else 1)
        self.assertEqual([v+1 for v in cases["cascade"]["nodes"]], [9, 19, 3, 20, 2, 4, 1])
        switch = cases["switch"]["observations"]
        self.assertEqual([[x ^ y for x, y in zip(row, switch[0])] for row in switch],
                         cases["double"]["observations"])

    def test_indistinguishable_and_invalid(self):
        ports = cover.network(9)
        self.assertEqual(boundary.recursive_minimum(ports, [[]])[0], [])
        a, b = ports[0][:2]
        self.assertIsNone(boundary.recursive_minimum(ports, [[(a, 0)], [(b, 0)]])[0])
        for bad in ([[(a, 0)], [(0, a)]], [[(a, 0)]*2, [(b, 0)]*2]):
            with self.assertRaises(ValueError):
                boundary.recursive_minimum(ports, bad)

    def test_all_subsets_of_local_changes(self):
        ports, starts = boundary.random_case(boundary.Random(31), 27, False)
        for k in range(len(starts)):
            for alts in combinations(starts[1:], k):
                states = [starts[0], *alts]
                logs = cover.measure(ports, states)
                chosen, _ = boundary.recursive_minimum(ports, states)
                self.assertTrue(cover.verifies(logs, chosen, len(cover.minimum(logs))))

    def test_selectors_are_simple_connected_port_graphs(self):
        for edges in ([], [(0, 1), (0, 2), (1, 2)]):
            ports, starts = boundary.selectors(5+len(edges), boundary.incidence(3, edges))
            for v, row in enumerate(ports):
                self.assertGreaterEqual(len(row), 2)
                self.assertEqual(len(row), len(set(row)))
                self.assertNotIn(v, row)
                self.assertTrue(all(v in ports[w] for w in row))
            reached = {0}
            for _ in ports:
                reached |= {v for w in reached for v in ports[w]}
            self.assertEqual(len(reached), len(ports))
            self.assertTrue(all(u in ports[v] for state in starts for u, v in state))
