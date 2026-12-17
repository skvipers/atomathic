import json
import re
import unittest

from experiments.paths import ROOT

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace.succession import (
        FOLLOWUP, FOLLOWUP_SEEDS, GENERATIONS, MODES, RESULT, SEEDS,
        fit, freeze, game, initialize, invert, lineage, measure, modes, recruit,
        replace, snapshot, stream, summarize,
    )


@unittest.skipIf(np is None, "requires NumPy")
class SuccessionTests(unittest.TestCase):
    def test_inversion_and_frozen_roles(self):
        t = game(24)
        net = fit(t, 100, beta=7, steps=80)
        flipped = invert(net)
        left, right = net.forward(), flipped.forward()
        for i in (0, 1, 3):
            np.testing.assert_array_equal(left[i], right[i])
        np.testing.assert_array_equal(left[2], -right[2])
        for a, b in zip(net, invert(flipped)):
            np.testing.assert_array_equal(a, b)
        fresh = initialize(len(t), 908)
        for role in ("A", "V"):
            init = recruit(net, fresh, role)
            trained = fit(t, None, initial=init, beta=7, steps=20,
                          frozen_sender=role == "V", frozen_receiver=role == "A")
            for j in range(4):
                newbie = (j < 2) == (role == "A")
                self.assertIs(init[j], fresh[j] if newbie else net[j])
                self.assertEqual(np.array_equal(trained[j], init[j]), not newbie)

    def test_newcomers_and_reset(self):
        t = game(38)
        old = initialize(len(t), 10)
        fresh = stream(len(t), 110, 1)
        backup = [w.copy() for w in fresh]
        for mode in MODES:
            new = replace(t, old, fresh, mode, steps=3)
            for i, w in enumerate(new):
                self.assertFalse(np.shares_memory(w, old[i]))
                np.testing.assert_array_equal(fresh[i], backup[i])
        for a, b in zip(replace(t, old, fresh, "reset", 3),
                        replace(t, invert(old), fresh, "reset", 3)):
            np.testing.assert_array_equal(a, b)
        home = freeze(old)
        result = measure(t, home, home)
        self.assertEqual(result["read"], len(t))
        self.assertEqual(result["write"], len(t))
        self.assertEqual((result["old_cost"], result["new_cost"]), (0, 0))

    def test_saved_design(self):
        data = json.loads(RESULT.read_text(encoding="utf-8"))
        for limit in (38, 51):
            records = data[str(limit)]
            self.assertEqual([r["seed"] for r in records], list(SEEDS))
            for r in records:
                self.assertEqual(len(r["runs"]), len(modes(limit)) * GENERATIONS)
                for run in r["runs"]:
                    if run["mode"] == "reset":
                        self.assertEqual(run["different"], 0)
                        self.assertEqual(run["normal"]["read"], run["mirror"]["opposite"])
                    for name in ("normal", "mirror"):
                        row = run[name]
                        self.assertGreaterEqual(row["gap"], 0)
                        self.assertLessEqual(max(row["read"], row["write"]), limit - 9)
            scores = summarize(records, limit)
            for g in range(1, GENERATIONS + 1):
                self.assertEqual(scores["reset", g]["advantage"], 0)
            sample = lineage(game(limit), 100, generations=1)
            one = [r for r in records[0]["runs"] if r["generation"] == 1]
            for a, b in zip(one, sample["runs"], strict=True):
                for key in ("normal", "mirror"):
                    for field in ("read", "write", "gap", "old_cost", "new_cost"):
                        self.assertEqual(a[key][field], b[key][field])

    def test_followup(self):
        long = json.loads(FOLLOWUP.read_text(encoding="utf-8"))["51"]
        self.assertEqual([r["seed"] for r in long], list(FOLLOWUP_SEEDS))
        self.assertTrue(set(SEEDS).isdisjoint(FOLLOWUP_SEEDS))
        summary = summarize(long, 51)
        self.assertEqual(len(summary), 48)
        self.assertEqual(summary["V-A-10", 24]["read"], 440 / 672)
        self.assertEqual(summary["V-A-joint", 24]["read"], 188 / 672)
        for r in long:
            s = summarize([r], 51)
            self.assertGreater(s["V-A-10", 24]["advantage"], s["V-A-joint", 24]["advantage"])
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        for name, file in (("nnGenerations", RESULT), ("nnFollowup", FOLLOWUP)):
            browser = json.loads(re.search(f'id="{name}">(.*?)</script>', html, re.S)[1])
            self.assertEqual(browser, snapshot(json.loads(file.read_text(encoding="utf-8"))["51"]))
