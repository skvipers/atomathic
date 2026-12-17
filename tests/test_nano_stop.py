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
    from experiments.workspace import nano_once as once, nano_stop as stop
    from experiments.workspace import nano_repeat as repeat, nano_limit as limit
    from experiments.workspace import nano_margin as margin


def saved(module):
    return json.loads(module.RESULT.read_text(encoding="utf-8"))


@unittest.skipIf(np is None, "requires NumPy")
class NanoStopTests(unittest.TestCase):
    def test_schedule_control(self):
        counts = once.compare(saved(once), saved(once.receiver))
        self.assertEqual(counts["180/serial"], [8, 3, 4])
        self.assertEqual(counts["180/once"], [1, 0, 0])
        self.assertEqual(stop.signature(3), stop.cues.expr.SIG)

    def test_terminal_sign_and_fold(self):
        for n in range(1, 7):
            codes = stop.cases(n)
            self.assertEqual(len(codes), 2**(n+2))
            self.assertEqual(len({tuple(stop.tokens(c)) for c in codes}), len(codes)//2)
            w = stop.weights(codes, n)
            self.assertTrue(np.all(w[:, 2:-1, 2] == 1))
            self.assertTrue(np.all(w[:, -1, 2] == -1))
            np.testing.assert_array_equal(w[::2, :-1], w[1::2, :-1])
            for i, c in enumerate(codes):
                self.assertEqual(stop.fold_of(c), stop.fold_of(codes[i^1]))
                self.assertEqual(stop.tokens(c), stop.tokens(codes[i^1]))
                self.assertEqual(w[i, -1, 3], 2*c[-1]-1)
            if n > 1:
                shorter = stop.weights(stop.cases(n-1), n-1)
                np.testing.assert_array_equal(w[::2, :-2], shorter[:, :-1])
                np.testing.assert_array_equal(w[::2, -2, 3], shorter[:, -1, 3])
        train = [{tuple(stop.tokens(c)) for n in (1, 2) for c in stop.cases(n)
                  if stop.fold_of(c) == k} for k in (0, 1)]
        self.assertEqual([len(s) for s in train], [6, 6])
        self.assertFalse(train[0] & train[1])

    def test_variable_length(self):
        data = saved(stop)
        for k in (-1, 0, 1):
            t = data[f"3/{k}"]["tables"]
            for n in (1, 2):
                counts = stop.score(t[str(n)]["full"], n, k)
                self.assertEqual(counts[0], counts[-1])
        t = data["3/-1"]["tables"]
        self.assertEqual(stop.words(t["1"]["silence"][4]), ["b", "-", "a", "*", "c", "}"])
        self.assertEqual(stop.words(t["1"]["full"][4]), ["b", "-", "a", "}"])
        self.assertTrue(all(stop.words(s)[3:] == ["+", "c", "}"] for s in t["2"]["no_sign"]))
        # The next decision cannot affect an earlier one.
        for mode in ("silence", "no_gate"):
            for i, s in enumerate(t["2"][mode]):
                self.assertEqual(stop.words(s)[:4], stop.words(t["1"][mode][i//2])[:4])

    def test_transfer(self):
        tables = saved(stop)["5/-1"]["tables"]
        self.assertEqual(stop.score(tables["4"]["full"], 4), [64,48,48,48,44,44,42,42,42])
        self.assertEqual(repeat.pairs(tables["4"]["full"], 4), [42,21,0])
        self.assertEqual(repeat.pairs(saved(repeat)["tables"]["4"]["full"], 4), [48,24,0])
        data = saved(limit)
        for arity in ("5", "7"):
            for n, table in data[arity]["tables"].items():
                self.assertEqual(len(table), len(stop.cases(int(n))))
                counts = stop.score(table, int(n))
                self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertEqual(data["audit"]["360"]["short"], data["5"]["tables"]["1"])

    def test_view(self):
        html = (stop.cues.expr.base.ROOT / "web/index.html").read_text(encoding="utf-8")
        view = json.loads(re.search('id="ngateData">(.*?)</script>', html, re.S)[1])
        self.assertEqual(view, limit.snapshot(saved(limit)))

    def test_branches_and_numerics(self):
        data = saved(limit)
        t = data["7"]["tables"]
        self.assertEqual([len(s) for s in limit.branches(t).values()], [3, 6, 6, 16, 41])
        self.assertEqual(repeat.pairs(t["6"], 6), [178, 89, 0])
        self.assertTrue(all(stop.words(s)[:3] == ["b", "/", "e"] for s in t["6"][192:]))
        self.assertEqual(repeat.pairs(t["4"], 4), [40, 17, 7])
        r = saved(margin)["results"]
        self.assertEqual(len(r), 32)
        for key, (choice, gap, diff) in r.items():
            self.assertEqual(diff, 0)
            self.assertEqual(choice, "a" if key.startswith("24/") else "e")
            self.assertEqual(gap > 0, choice == "a")

    @unittest.skipUnless(shutil.which("node"), "requires Node")
    def test_controls(self):
        js = """
const fs=require('fs'), assert=require('assert'),html=fs.readFileSync('web/index.html','utf8'),
      js=fs.readFileSync('web/app.js','utf8');
const els={}, element=()=>({children:[],append(x){this.children.push(x)},
    replaceChildren(...v){this.children=v},setAttribute(name,v){this[name]=v}});
const $=id=>els[id]??=element(),document={createElement:element};
$('ngateData').textContent=html.split('id="ngateData">')[1].split('</script>')[0];
$('ngateSeries').value='short';$('ngateFirst').selectedIndex=2;
function Option(t,v){this.text=t;this.value=v}
eval(js.slice(js.indexOf('function showStopping()'),js.indexOf('function showIntervention()'))+';showStopping()');
const data=JSON.parse($('ngateData').textContent);
assert.equal($('ngateActual').textContent,'b - a }');
for(const [key,series] of Object.entries(data)){
  $('ngateSeries').value=key;$('ngateSeries').onchange();
  const buttons=()=> $('ngateSteps').children;
  buttons()[0].children[1].onclick();
  for(const [len,tables] of Object.entries(series)){
    const n=+len;
    if(n>1)buttons()[n-2].children[2].onclick();
    assert.equal(buttons().length,n);
    for(let i=0;i<tables.full.length;i++){
      $('ngateFirst').selectedIndex=i>>n;
      for(let j=0;j<n;j++)buttons()[j].children[3+((i>>(n-1-j))&1)].onclick();
      for(const [mode,table] of Object.entries(tables)){
        $('ngateMode').value=mode;$('ngateMode').onchange();
        assert.equal($('ngateActual').textContent,table[i]+(table[i].endsWith('}')?'':' …'));
        assert.equal($('ngateGoal').textContent, JSON.parse(process.env.TARGETS)[n][i]);
      }
    }
  }
}
"""
        import os
        goals = {n: [" ".join(stop.tokens(c)) for c in stop.cases(n)] for n in range(1, 7)}
        subprocess.run(["node"], input=js.encode(), check=True, cwd=stop.cues.expr.base.ROOT,
                       env=dict(os.environ, TARGETS=json.dumps(goals)))
