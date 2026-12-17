import json
import re
import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace import nano_noise as noise


@unittest.skipIf(np is None,"requires NumPy")
class NoiseTests(unittest.TestCase):
    def test_design(self):
        result = json.loads(noise.RESULT.read_bytes())
        v = np.array(json.loads(noise.letter.RESULT.read_bytes())["vectors"],dtype=np.float32)
        variants = dict(noise.variants(v))
        self.assertEqual(len(variants),52)
        self.assertEqual(variants.keys(),result["tables"].keys())
        self.assertTrue(all(len(set(row))<=7 for row in variants["bits/3"]))
        self.assertEqual(np.count_nonzero(np.all(variants["drop/11/10"]==0,axis=0)),128)
        self.assertEqual(noise.bits_cost(3),1936)
        for key,table in result["tables"].items():
            m,p = noise.metrics(table),noise.paired(table)
            self.assertEqual((sum(m[:3]),sum(p[:3]),sum(m[3:]),sum(p[3:])),(16,8,56,56))
            if key.startswith("bits/") and int(key[-1])>=3:
                self.assertEqual(m,[16,0,0,56,0,0])
        for key,rows in result["controls"].items():
            replayed = noise.replay(result["tables"][key])
            words = noise.letter.d.stop.words
            self.assertEqual(list(map(words,rows)),list(map(words,replayed)))

    def test_silent_error(self):
        result = json.loads(noise.RESULT.read_bytes())
        for seed in noise.SEEDS:
            table = result["tables"][f"drop/{seed}/10"]
            self.assertEqual(noise.letter.decode(noise.replay(table)),"Нравет, Дам!")
            self.assertEqual(noise.paired(table),[7,0,1,52,0,4])
        self.assertEqual(noise.paired(result["tables"]["drop/large/25"]),[3,2,3,18,10,28])
        html = (noise.letter.d.expr.base.ROOT / "web/index.html").read_text(encoding="utf-8")
        view = json.loads(re.search('id="nletterNoise">(.*?)</script>',html,re.S)[1])
        self.assertEqual(view,noise.snapshot(result))
