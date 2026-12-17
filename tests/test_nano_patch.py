import json
import re
import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace import nano_bridge as base, nano_conflict as conflict, nano_patch as patch
    from experiments.workspace import nano_boundary as boundary
    from experiments.workspace.nano_streams import DEPTHS, prompt, tasks


@unittest.skipIf(np is None, "requires NumPy")
class PatchTests(unittest.TestCase):
    def test_examples(self):
        old = list(base.tasks())
        fresh = tasks()
        self.assertEqual(len(fresh), 288)
        self.assertEqual(fresh[:96], old[:96])
        for lang in ("en", "ru", "rust"):
            self.assertFalse({r[lang] for r in fresh[96:]} & {r[lang] for r in old})
        self.assertEqual([r["op"] for r in fresh], list(range(4))*72)

    def test_neutral(self):
        class Tokenizer:
            def encode(self, text):
                return list(text)
            def encode_special(self, text):
                return text
            def get_bos_token_id(self):
                return "bos"
        tok = Tokenizer()
        for typ in base.TYPES:
            seqs = {tuple(prompt(tok, r, "rust", neutral=True))
                    for r in tasks() if typ in r["prefix"]}
            self.assertEqual(len(seqs), 1)
            self.assertIn("Compute the result.", "".join(seqs.pop()))

    def test_no_target_leak(self):
        rng = np.random.default_rng(676)
        keys = ["last", "scores", "core5", "mantle5", "core6", "mantle6", "core10", "mantle10"]
        data = {k: {f: rng.normal(size=(288, 9)) for f in keys}
                for k in ("large", *patch.SOURCES)}
        ix = np.flatnonzero(np.arange(288)//4 % 4 == 0)
        first = list(patch.patches(data, ix, 10))
        for field in data["large"].values():
            field[96:] = np.nan
        for (name, x, m), (_, y, n) in zip(first, patch.patches(data, ix, 10), strict=True):
            if name.startswith("oracle"):
                self.assertTrue(np.isnan(y if y is not None else n).all())
            else:
                np.testing.assert_equal(x, y)
                np.testing.assert_equal(m, n)
            self.assertEqual(x is None, name.endswith("/mantle"))
            self.assertEqual(m is None, name.endswith("/core"))

    def test_saved(self):
        for path, length in ((patch.RESULT, 192), (patch.PREVIOUS, 224)):
            result = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(len(result["native"]), length)
            self.assertEqual(len(result["runs"]), 1+len(DEPTHS)*21)
            for record in result["runs"].values():
                self.assertEqual(len(record["tail"]), length)
                self.assertEqual(len(record["pred"]), length)
                self.assertTrue(np.isin(record["pred"], range(4)).all())
                self.assertTrue(np.isin(record["tail"], range(len(result["tokens"]))).all())
        fresh = json.loads(patch.RESULT.read_text(encoding="utf-8"))
        scores = patch.evaluate(fresh)
        html = (base.ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(patch.snapshot(fresh), json.loads(re.search('id="npData">(.*?)</script>', html, re.S)[1]))
        self.assertEqual(scores["neutral"][0], [16, 19, 16])
        self.assertEqual(scores["16/oracle/core"][0], [57, 64, 57])
        self.assertEqual(scores["16/ru/last"][0], [49, 42, 49])

    def test_opposing_prompts(self):
        i = np.arange(64)
        others = np.stack(list(conflict.contexts().values()))
        self.assertTrue((others//4 == i//4).all())
        for col, pos in zip(others.T, i):
            self.assertEqual(set(col%4), set(range(4))-{pos%4})
        result = json.loads(conflict.RESULT.read_text(encoding="utf-8"))
        self.assertEqual(set(result["layers"]), set(map(str, conflict.LAYERS)))
        self.assertEqual(result["native"], json.loads(patch.RESULT.read_text(encoding="utf-8"))["native"][:64])
        for methods in conflict.evaluate(result).values():
            for match, correct, total, donor, host, actual in methods.values():
                self.assertLessEqual(max(match, correct), 64)
                self.assertLessEqual(donor + host, total)
                self.assertLessEqual(actual, 192)

    def test_inner_boundary(self):
        data = json.loads(boundary.RESULT.read_text(encoding="utf-8"))
        html = (base.ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(boundary.snapshot(data), json.loads(re.search('id="ncData">(.*?)</script>', html, re.S)[1]))
        scores = boundary.evaluate(data["direct"])
        self.assertEqual([scores[c][1] for c in boundary.CUTS], [16, 17, 134, 174, 175])
        for path, names in ((patch.RESULT, ("direct", "stories")),
                            (patch.PREVIOUS, ("previous", "previous_stories"))):
            full = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data[names[0]]["native"]+data[names[1]]["native"], full["native"])
        for row in data.values():
            for cut in boundary.CUTS:
                self.assertEqual(len(row[cut]), len(row["native"])*3)
                self.assertTrue(np.isin(row[cut], range(4)).all())
        # A constructed four-way disagreement must follow the donor, not the host.
        native = list(range(4))*4
        copied = [v for k in (1, 2, 3) for v in [(x+k)%4 for x in native]]
        fake = dict(native=native, **{c: copied for c in boundary.CUTS})
        self.assertEqual(boundary.evaluate(fake)["attention"], [48, 48, 0, 0])
