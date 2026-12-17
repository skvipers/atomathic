import json
import re
import shutil
import subprocess
import unittest
from itertools import product

from experiments.paths import ROOT
from experiments.workspace.protocol import outcomes

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace.neuralese import (
        RESULT, Frozen, compress, cross, demo, diagnose, dictionary, fit, freeze, game,
        initialize, loss_grad,
    )


class EquivalentAssignments(unittest.TestCase):
    def test_two_transfers_each(self):
        for d in (*range(19, 85), 200):
            times = [max(44, d+12)] + [max(70, d+12)] * 4
            times += [max(70, d+32), max(70, d+38)]
            for a, b in product((3, 5, 6), repeat=2):
                self.assertEqual(sorted(outcomes(d, a, b)), sorted(times))
        self.assertNotEqual(sum(outcomes(18, 5, 5)), sum(outcomes(18, 5, 6)))
        self.assertNotEqual(sum(outcomes(19, 0, 3)), sum(outcomes(19, 0, 6)))


@unittest.skipIf(np is None, "requires NumPy")
class NeuraleseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads(RESULT.read_text(encoding="utf-8"))
        cls.main = [r for r in cls.records if "pairs" in r]

    def test_gradients(self):
        net = initialize(3, 12)
        for log in (True, False):
            table = np.random.default_rng(77).uniform(.1, 2, (3, 8, 8))
            _, derivatives = loss_grad(net, table, log)
            for w, grad in zip(net, derivatives):
                for i in np.ndindex(w.shape):
                    orig = w[i]
                    w[i] = orig + 1e-5
                    plus = loss_grad(net, table, log)[0]
                    w[i] = orig - 1e-5
                    minus = loss_grad(net, table, log)[0]
                    w[i] = orig
                    self.assertAlmostEqual(grad[i], (plus - minus) / 2e-5, places=7)

    def test_replay(self):
        self.assertEqual(len(self.records), 16)
        self.assertEqual(sum(len(s["runs"]) for s in self.records), 256)
        for r, hits, compressed in zip(self.main, (15, 15, 16, 10), (0, 15, 16, 10), strict=True):
            t = game(r["limit"])
            self.assertEqual(r["optimum"], t.min(axis=(1, 2)).sum())
            k = r["symbols"]
            self.assertEqual(r["frontier"].index(r["optimum"]) + 1, k)
            self.assertEqual(sum(x["total"] == r["optimum"] for x in r["runs"]), hits)
            self.assertEqual(sum(x["compressed"][k-1] == r["optimum"] for x in r["runs"]), compressed)
            pairs = [Frozen(**{k: np.array(v) for k, v in p.items()}) for p in r["pairs"]]
            for net, stats in zip(pairs, r["runs"], strict=True):
                np.testing.assert_array_equal(net.decode(net.msg), net.b)
                unrestricted = compress(t[np.arange(len(t)), net.a], range(8), k)[0]
                self.assertEqual(unrestricted == r["optimum"], r["limit"] != 38)
                self.assertEqual(dict(seed=stats["seed"], **diagnose(t, net)), stats)
                self.assertEqual(stats["changed_same"], 0)
                for x, bound in zip(stats["compressed"], r["frontier"]):
                    self.assertGreaterEqual(x, bound)
            self.assertEqual(cross(t, pairs), r["cross"])
            trained = freeze(fit(t, 100, beta=7))
            np.testing.assert_array_equal(trained.a, pairs[0].a)
            np.testing.assert_array_equal(trained.b, pairs[0].b)

    @unittest.skipUnless(shutil.which("node"), "requires Node.js")
    def test_web(self):
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        snapshot = json.loads(re.search(r'id="nnData">(.*?)</script>', html, re.S)[1])
        self.assertEqual(snapshot, demo(self.records))
        src = (ROOT / "web/app.js").read_text(encoding="utf-8")
        js = src[src.index("function workspaceQueue("):src.index("function showQueue(")]
        js += src[src.index("const neuralColors"):src.index("function showNeural(")]
        js += """
        const nets=JSON.parse(require('fs').readFileSync(0,'utf8')), rows=[];
        for(const a of nets)for(const b of nets)for(let d=10;d<=51;d++){
          for(const s of [d,61-d])rows.push(neuralTrial(a,b,d,s).rows);
        }
        console.log(JSON.stringify(rows));
        """
        raw = subprocess.check_output(["node", "-e", js], input=json.dumps(snapshot), text=True)
        pairs = [Frozen(**{k: np.array(v) for k, v in p.items()}) for p in self.main[-1]["pairs"][:4]]
        expected = []
        for source, target in product(pairs, repeat=2):
            translated, _ = dictionary(source, target, by_count=True)
            direct = target.decode(source.msg)
            for i, a in enumerate(source.a):
                for j in (i, 41 - i):
                    labels = (source.b[i], source.b[j], direct[j], translated[j])
                    expected.append([dict(b=b, total=sum(outcomes(10+i, int(a), int(b)))) for b in labels])
        self.assertEqual(json.loads(raw), expected)
