import json
import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace import nano_delay as delay, nano_condition as condition, nano_xor as xor


def saved(module):
    return json.loads(module.RESULT.read_bytes())


@unittest.skipIf(np is None, "requires NumPy")
class DelayTests(unittest.TestCase):
    def test_schedule(self):
        codes = delay.cases("xor")
        w = delay.design("xor", codes)
        self.assertEqual(w.shape, (16,3,4))
        np.testing.assert_array_equal(w[::2,:2], w[1::2,:2])
        for i in range(0,16,4):
            for a,b in [(i,i+3),(i+1,i+2)]:
                self.assertEqual(delay.goal(codes[a]),delay.goal(codes[b]))
                np.testing.assert_array_equal(w[a,:,2:]+w[b,:,2:], 0)
        early = delay.design("early",delay.cases("early"))
        np.testing.assert_array_equal(early[:,2],0)
        self.assertEqual(len(set(delay.texts())),64)

    def test_delay(self):
        original = saved(delay)
        summary = delay.summary(original)
        self.assertEqual(summary["early/0/all"], [8,4])
        self.assertEqual(summary["early/0/omit2"], [4,0])
        self.assertEqual(summary["early/1/all"], [3,1])
        self.assertEqual(summary["omi"], [29,29,29])
        self.assertEqual(summary["text"], [28,28,28])
        data = saved(xor)
        self.assertEqual(data["0"]["180"],original["xor"]["-1"]["all"])
        for seed, row in data.items():
            for step in ("180","360"):
                self.assertEqual(xor.score(row[step]),[8,0] if seed=="0" else [16,4])

    def test_condition(self):
        data = saved(condition)
        scores = condition.evaluate(data)
        self.assertEqual(data["-1"]["all"],saved(xor)["1"]["180"])
        self.assertEqual(scores["0/all"], [16,16,4,4])
        self.assertEqual(scores["1/all"], [5,9,4,0])
        for mode in ("early_off","late_off"):
            self.assertEqual(scores["0/"+mode], [8,8,4,0])
            self.assertEqual(scores["1/"+mode], [4,8,4,0])
