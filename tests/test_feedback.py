import json
import re
import unittest

from experiments.paths import ROOT

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace.feedback import (
        RESULT, SEEDS, MODES, environment, initialize, learn, lineage, summarize,
    )
    from experiments.workspace.questions import EVEN, ODD, calibrate, snapshot
    from experiments.workspace.repertoire import bounds, budget, witness
    from experiments.workspace.succession import FOLLOWUP


@unittest.skipIf(np is None, "requires NumPy")
class FeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(RESULT.read_text(encoding="utf-8"))

    def test_constant_feedback(self):
        net = initialize(42, 3)
        seen = []

        def play(a, b, event):
            self.assertEqual(a.shape, (42, 6))
            self.assertEqual(b.shape, a.shape)
            self.assertTrue(((0 <= event) & (event < 7)).all())
            seen.append(a.size)
            return np.full_like(a, 70)

        result = learn(net, play, 10, 4)
        self.assertEqual(sum(seen), 4 * 42 * 6)
        for old, new in zip(net, result):
            np.testing.assert_array_equal(old, new)

    def test_replay_and_design(self):
        exact = json.loads(FOLLOWUP.read_text(encoding="utf-8"))["51"]
        for key, rows in self.data.items():
            self.assertEqual([r["seed"] for r in rows], list(SEEDS[key]))
            first = lineage(rows[0]["seed"], key == "sampled", generations=1)
            self.assertEqual(first["runs"], [r for r in rows[0]["runs"] if r["generation"] == 1])
            for i, row in enumerate(rows):
                if key == "original":
                    self.assertEqual(row["founder"]["b"][-1], exact[i]["founder"]["last"])
                self.assertEqual([(r["mode"], r["generation"]) for r in row["runs"]],
                                 [(m, g) for m in MODES for g in range(1, 25)])
                for mode in MODES:
                    dst = row["final"][mode]
                    def decode(msg):
                        return (np.array(msg) @ dst["receiver"] + dst["bias"]).argmax(axis=1)
                    np.testing.assert_array_equal(decode(dst["msg"]), dst["b"])
                    np.testing.assert_array_equal(decode(row["founder"]["msg"]), dst["direct"])
            scores = summarize(rows, 51)
            expected = (195, 113) if key == "original" else (289, 238)
            for mode, count in zip(MODES, expected):
                self.assertEqual(scores[mode, 24]["read"], count / 672)

    def test_hidden_answers_and_budget(self):
        row = self.data["sampled"][0]
        before = calibrate(row, "slow")
        clone = json.loads(json.dumps(row))
        for i in ODD:
            clone["founder"]["b"][i] = -1
            clone["final"]["slow"]["b"][i] = -1
        np.testing.assert_array_equal(calibrate(clone, "slow"), before)
        self.assertFalse(set(EVEN) & set(ODD))
        self.assertEqual(budget(self.data["original"])[0][3:], [336] * 18)
        counts, misses = budget(self.data["sampled"])
        self.assertEqual(counts[4:7], [334, 336, 335])
        self.assertEqual(misses, [(300, 29, 6, 4, 6), (312, 25, 4, 6, 4)])

    def test_open_channel_and_ties(self):
        # A tie confined to x=1 is outside the channel.
        self.assertIsNone(witness([[1, 0], [0, 0]], [0, 1], 0))
        # A tie on the interior segment x=0 favours the first action.
        self.assertEqual(witness([[0, 1, -1], [0, 0, 0]], [0]*3, 0), (0, 0))
        self.assertIsNone(witness([[1, 0, -1], [0, 0, 0]], [0]*3, 1))
        self.assertIsNone(witness([[0, 0], [0, 0]], [0, 0], 1))

    def test_ceiling(self):
        table = environment().sum(axis=-1)
        for key, rows in self.data.items():
            expected = [(113, 151), (134, 134)] if key == "original" else [(266, 296), (289, 289)]
            for mode, counts in zip(MODES, expected):
                totals = sum(bounds(row, mode, table) for row in rows)
                self.assertEqual(tuple(totals[:, 0]), (*counts, 336))
                self.assertTrue((np.diff(totals[:, 2]) <= 0).all())

    def test_website(self):
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        saved = json.loads(re.search('id="nqData">(.*?)</script>', html, re.S)[1])
        self.assertEqual(saved, snapshot(self.data))
        self.assertEqual(saved["original"]["slow"]["5+5"][:5], [336, 329, 336, 113, 225])
        self.assertEqual(saved["sampled"]["slow"]["5+5"][:5], [334, 327, 321, 261, 312])
