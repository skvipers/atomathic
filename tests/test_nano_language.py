import json
import re
import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace import nano_heads as heads, nano_dictionary as dictionary
    from experiments.workspace import nano_expression as expr, nano_readout as readout
    from experiments.workspace import nano_equivalence as eq


@unittest.skipIf(np is None, "requires NumPy")
class NanoLanguageTests(unittest.TestCase):
    def test_heads(self):
        data = json.loads(heads.RESULT.read_text())
        selected = heads.select_heads(data["discovery"]["results"])
        self.assertEqual(list(i+1 for i in selected), data["top"])
        self.assertEqual(tuple(sorted(selected)), dictionary.CHANNEL)
        self.assertEqual(len(heads.subsets(selected)), 15)
        donors = heads.targets().reshape(3, -1)
        for i in range(64):
            self.assertEqual(set(donors[:, i]), set(range(i//4*4, i//4*4+4)) - {i})
        for name in heads.conditions():
            scores = data[name]["results"]
            self.assertEqual(len(scores), 37)
            for total, flips, held, gain, other in scores.values():
                self.assertLessEqual(flips+held, total)
                self.assertTrue(np.isfinite(gain))
                self.assertLessEqual(total+other, 192)

    def test_independent_signal_capture(self):
        data = json.loads(dictionary.RESULT.read_text())
        groups = json.loads(heads.RESULT.read_text())
        stats = dictionary.summary(data)
        for k in heads.conditions():
            self.assertEqual(groups[k]["native"], [r[0] for r in data[k]["answers"]])
            self.assertEqual(groups[k]["results"]["1+2+3+10"][:2], stats[k][-2:])
        self.assertEqual(stats["new"], [64, 64, 64, 63, 64, 192, 158])
        self.assertEqual(groups["new"]["results"]["4+5+6+7+8+9+11+12+13+14+15+16+17+18+19+20"][1], 0)
        self.assertEqual(data["new"]["answers"][0][1], 1)
        html = (heads.base.ROOT / "web/index.html").read_text(encoding="utf-8")
        saved = json.loads(re.search('id="nmData">(.*?)</script>', html, re.S)[1])
        self.assertEqual(saved, dictionary.snapshot(data, groups))

    def test_design(self):
        rows = list(expr.tasks())
        self.assertEqual(len(rows), 96)
        for field in ("en", "ru"):
            self.assertEqual(len({r[field] for r in rows}), 96)
        labels = [r["bits"] for r in rows]
        for j in range(0, 96, 8):
            self.assertEqual(labels[j:j+8], labels[:8])
        self.assertEqual(len(set(labels)), 8)
        self.assertEqual(readout.measure(labels[32:]), [[32,32,32,32,16,16,16]]*2)

    def test_expressions(self):
        data = json.loads(expr.RESULT.read_text())
        scores = expr.evaluate(data)
        self.assertEqual(len(data), 22)
        for key in data:
            valid, correct, extra = eq.audit(data[key])
            self.assertGreaterEqual(valid, correct)
            self.assertEqual(correct, sum(r[-1] for r in scores[key]))
            self.assertEqual(extra, [])
            if key.endswith("/1"):
                self.assertEqual(correct, 0)
        self.assertEqual(eq.audit(data["native"])[:2], (61, 4))
        self.assertEqual(len(eq.signature("a/b+c")), 180)
        self.assertEqual(eq.signature("(b-a)+c"), eq.signature("c+b-a"))
        self.assertNotEqual(eq.signature("b-a+c"), eq.signature("a-b+c"))
        self.assertIsNone(eq.signature("a/b/c"))
        self.assertIsNone(eq.signature("a(b)"))
        self.assertEqual(eq.value(eq.ast.parse("a/b", mode="eval").body, dict(a=-3, b=2)), -1)

    def test_supervised(self):
        data = json.loads(readout.RESULT.read_text())
        self.assertEqual(readout.measure(data["large"]["last"]),
                         [[30,32,16,15,14,16,0], [29,32,26,23,13,16,10]])
        self.assertEqual(data["large"]["last"][52], [1,0,0])
        self.assertEqual(data["ru"]["last"][52], [1,0,0])
        self.assertEqual(readout.measure(data["large"]["text"])[1][3], 24)
        html = (heads.base.ROOT / "web/index.html").read_text(encoding="utf-8")
        saved = json.loads(re.search('id="nmExamples">(.*?)</script>', html, re.S)[1])
        self.assertEqual(saved, readout.snapshot(data, json.loads(expr.RESULT.read_text())["native"]))
