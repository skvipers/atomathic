import json
import re
import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace.nano_bridge import (
        RESULT, ROOT, TRAIN, bridge, mapping, pair_weights, snapshot, story_splits, tasks,
    )


@unittest.skipIf(np is None, "requires NumPy")
class NanoBridgeTests(unittest.TestCase):
    def test_separation(self):
        rows = list(tasks())
        self.assertEqual(len(rows), 320)
        for part in (rows[:TRAIN], rows[TRAIN:TRAIN+96], rows[TRAIN+96:]):
            self.assertEqual([r["op"] for r in part], list(range(4))*(len(part)//4))
        for field in ("en", "ru", "rust"):
            train = {r[field] for r in rows[:TRAIN]}
            self.assertFalse(train.intersection(r[field] for r in rows[TRAIN:]))
        self.assertEqual(len({r["en"] for r in rows[TRAIN+96:]}), 32)

    def test_linear_head(self):
        rng = np.random.default_rng(99)
        a, b = rng.normal(size=(24, 8)), rng.normal(size=(24, 16))
        head = rng.normal(size=(16, 4))
        w = mapping(a, rng.normal(size=(10, 8)))
        np.testing.assert_allclose(w.sum(axis=1), 1)
        np.testing.assert_allclose((w @ b) @ head, w @ (b @ head), atol=1e-12)

    def test_question_count(self):
        rng = np.random.default_rng(77)
        matrices = pair_weights(rng.normal(size=(80, 8)), [str(i) for i in range(80)])
        self.assertEqual(np.count_nonzero(matrices["five"].any(axis=0)), 5)
        for matrix in matrices["random"]:
            self.assertEqual(np.count_nonzero(matrix.any(axis=0)), 5)
        for matrix in matrices.values():
            np.testing.assert_allclose(matrix.sum(axis=-1), 1, atol=1e-10)

    def test_no_test_target_access(self):
        rng = np.random.default_rng(43)
        src = dict(hidden=rng.normal(size=(320, 8)), scores=rng.normal(size=(320, 4)))
        dst = dict(hidden=rng.normal(size=(320, 4)), scores=rng.normal(size=(320, 4)))
        def read(x, full=False):
            return x.argmax(axis=-1)
        res = bridge(src, dst, "ru", read, list(range(4)))
        for arr in dst.values():
            arr[TRAIN:] = np.nan
        self.assertEqual(res, bridge(src, dst, "ru", read, list(range(4))))

    def test_saved(self):
        data = json.loads(RESULT.read_text(encoding="utf-8"))
        self.assertEqual(len(data["paths"]), 6)
        for name in ("small", "large"):
            self.assertEqual(data["models"][name]["head_disagreements"], 0)
        for methods in data["paths"].values():
            for method, p in methods.items():
                self.assertEqual(np.shape(p), (64 if method in ("random", "shuffled") else 1, 224))
                self.assertTrue(np.isin(p, range(-int(method == "free"), 4)).all())
        pred = np.array(data["paths"]["en-large"]["full"][0])
        self.assertEqual((pred[:96] == np.arange(96)%4).sum(), 67)
        self.assertEqual((pred[96:] == np.arange(128)%4).sum(), 42)
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        saved = json.loads(re.search('id="nbData">(.*?)</script>', html, re.S)[1])
        self.assertEqual(saved, snapshot(data))

    def test_story_holdout(self):
        splits = list(story_splits())
        self.assertEqual(len(splits), 56)
        for test, train in splits:
            self.assertNotIn(test, train)
            self.assertEqual(len(set(train)), 6)
        self.assertEqual(len(set((i, tuple(j)) for i, j in splits)), 56)
