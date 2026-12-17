import json
import re
import shutil
import subprocess
import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace import nano_cues as cues, nano_receiver as receiver
    from experiments.workspace import nano_wording as wording, nano_unseen as unseen


def saved(module):
    return json.loads(module.RESULT.read_text(encoding="utf-8"))


@unittest.skipIf(np is None, "requires NumPy")
class NanoCueTests(unittest.TestCase):
    def test_schedule(self):
        delta = np.eye(3)
        seq = cues.schedule(delta, 1)
        self.assertEqual(list(seq), [0, 1, 3])
        np.testing.assert_array_equal(sum(seq.values()), 2*cues.CODES-1)
        np.testing.assert_array_equal(cues.schedule(delta, 1, "once")[0], sum(seq.values()))
        for i, p in enumerate(cues.POSITIONS):
            self.assertNotIn(p, cues.schedule(delta, 1, "omit"+str(i)))
        self.assertEqual(cues.indices(cues.CODES).tolist(), list(range(8)))

    def test_first_and_operators(self):
        data = saved(cues)
        self.assertEqual([cues.eq.audit(v)[1:] for v in data["forced"].values()],
                         [(19, []), (43, []), (43, []), (64, [])])
        self.assertEqual([sum(receiver.exact(data["channel"][k+"/8"]))
                          for k in ("serial", "once", "first", "held")], [4, 0, 8, 3])

    def test_wording(self):
        cases = wording.cases()
        for row in cases["xy"]+cases["alt_xy"]:
            self.assertTrue(row["rust"].startswith("Write a Rust function. "))
            self.assertIn("fn calc(x:", row["rust"])
            self.assertTrue(row["prefix"].endswith(" { x"))
            self.assertIsNone(re.search(r"\b[ab]\b", row["en"]))
        data = saved(wording)
        self.assertEqual(data["direct"]["answers"], saved(wording.dictionary)["new"]["answers"])
        self.assertEqual([v[1] for v in wording.dictionary.summary(data).values()], [64, 64, 49, 43])

    def test_receiver(self):
        results = saved(receiver)
        data = results["180"]["-1"]["tables"]
        self.assertEqual({k: sum(receiver.exact(v)) for k, v in data.items()},
                         dict(serial=8, once=0, first=8, omit0=4, omit1=0, omit2=0))
        self.assertEqual(cues.evaluate({"channel": data})["serial"],
                         dict(true=64, text=52, text_ru=52, large=38, small=26, en=36, ru=27))
        for i, value in enumerate(data["omit2"]):
            self.assertEqual(value.split("}")[0].split(), cues.TASKS[i]["expr"].split()[:3])
        for kind in results.values():
            for fold in kind.values():
                for table in fold["tables"].values():
                    self.assertEqual(len(table), 8)

    def test_unseen(self):
        data = saved(unseen)
        for fold in (0, 1):
            train = set(cues.indices(np.tile(cues.CODES, (4, 1))[cues.train_mask(fold)]))
            test = set(cues.indices(np.tile(cues.CODES, (8, 1))[unseen.test_mask(fold)]))
            self.assertEqual(len(train), 4)
            self.assertEqual(len(test), 4)
            self.assertFalse(train & test)
            for codes in data[str(fold)]["bits"].values():
                self.assertEqual(np.shape(codes), (32, 3))
        scores = unseen.measure(data, saved(receiver))
        summed = {k: np.add(scores["0"][k], scores["1"][k]).tolist() for k in scores["0"]}
        self.assertEqual(summed["true"], [64,64,64,64,48,24,56,48])
        self.assertEqual(summed["ru"], [52,55,37,25,19,11,23,19])
        self.assertEqual(summed["text_en"][6], 36)
        self.assertEqual(summed["text_ru"][6], 23)

    def test_snapshot(self):
        html = (cues.expr.base.ROOT / "web/index.html").read_text(encoding="utf-8")
        view = json.loads(re.search('id="ncueData">(.*?)</script>', html, re.S)[1])
        self.assertEqual(view, receiver.snapshot(saved(receiver), saved(cues)))
        self.assertEqual(view["codes"]["ru"][52], 4)
        self.assertEqual(view["tables"]["serial"][4], "b - a + c")

    @unittest.skipUnless(shutil.which("node"), "requires Node")
    def test_controls(self):
        js = """
const fs=require('fs'), assert=require('assert'),html=fs.readFileSync('web/index.html','utf8'),
      js=fs.readFileSync('web/app.js','utf8');
const els={}, element=()=>({children:[],append(x){this.children.push(x)},add(x){this.children.push(x)},
    replaceChildren(){this.children=[]},setAttribute(name,v){this[name]=v}});
const $=id=>els[id]??=element(),document={createElement:element};
for(const id of ['ncueData','nmExamples'])$(id).textContent=html.split('id="'+id+'">')[1].split('</script>')[0];
$('ncueSource').value='ru';$('ncueProtocol').value='serial';$('ncueBits').children=[element(),element(),element()];
function Option(t,v){this.text=t;this.value=v}
eval(js.slice(js.indexOf("  const examples=JSON.parse($('nmExamples')"),js.indexOf("  const conflict=JSON.parse($('ncData')")));
assert($('ncueOutput').textContent.includes('100 → b - a + c'));
const d=JSON.parse($('ncueData').textContent);
for(const src of Object.keys(d.codes))for(const p of Object.keys(d.tables))for(let i=0;i<64;i++){
  $('ncueSource').value=src;$('ncueProtocol').value=p;$('nmTask').selectedIndex=i;$('nmTask').onchange();
  const n=d.codes[src][i];
  assert($('ncueOutput').textContent.includes('→ '+d.tables[p][n]+' ·'));
  for(let j=0;j<3;j++){
    $('ncueBits').children[j].onclick();
    assert($('ncueOutput').textContent.includes('→ '+d.tables[p][n^(4>>j)]+' ·'));
    $('ncueReset').onclick();assert($('ncueReset').disabled);
  }
}
"""
        subprocess.run(["node"], input=js.encode(), check=True, cwd=cues.expr.base.ROOT)
