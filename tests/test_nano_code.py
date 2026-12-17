import json
import re
import shutil
import subprocess
import unittest
from itertools import combinations

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace import nano_dictionary_game as game
    four = game.four
    code = game.code


@unittest.skipIf(np is None,"requires NumPy")
class CodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = json.loads(code.RESULT.read_bytes())
        cls.four = json.loads(four.RESULT.read_bytes())

    def test_splits(self):
        rows = [r for s in code.SPLITS for r in code.cases(s)]
        self.assertEqual(len(set(r[-1] for r in rows)),3136)
        fit = list(code.cases("fit"))
        self.assertEqual(len(fit),320)
        self.assertEqual(len(list(code.cases("pairs"))),128)
        self.assertTrue({(x,y) for _,x,y,_,_ in fit}.isdisjoint(
            {(x,y) for _,x,y,_,_ in code.cases("pairs")}))
        for split in code.SPLITS:
            rows = list(code.cases(split))
            self.assertEqual(2*sum(x>y for _,x,y,_,_ in rows),len(rows))
        self.assertEqual(self.binary["rust"],code.joint.letter.ALPHABET)
        np.testing.assert_array_equal(code.reward(fit,self.binary["rust"]).argmax(axis=2),
            np.array([int(x>y) for _,x,y,_,_ in fit])[:,None]^np.arange(2))

    def test_gradients(self):
        rng = np.random.default_rng(745)
        x = rng.normal(size=(5,3))
        r = code.reward(list(code.cases("fit"))[:5],self.binary["rust"])
        for k in (2,4):
            w = rng.normal(size=(3,2 if k==2 else 16))
            v = rng.normal(size=(2,k,2))
            partner = rng.permutation(5)
            def call():
                if k==2:
                    return code.gradient(x,w,v,r)
                return four.gradient(x,w,v,np.array([1,-1,1,-1,-1]),partner)
            _,dw,dv = call()
            for a,g in ((w,dw),(v,dv)):
                for index in np.ndindex(a.shape):
                    orig = a[index]
                    a[index] = orig+1e-5
                    plus = call()[0].sum()
                    a[index] = orig-1e-5
                    minus = call()[0].sum()
                    a[index] = orig
                    self.assertAlmostEqual((plus-minus)/2e-5,g[index],places=8)

    def test_binary(self):
        m = self.binary["methods"]["auto"]
        self.assertEqual(np.array(m["actions"])[:,0,0].sum(),12)
        np.testing.assert_array_equal(code.assess(m,"fit"),np.ones(32))
        np.testing.assert_array_equal(code.assess(m,"pairs"),np.full(32,127/128))
        for s in code.SPLITS:
            scores = code.assess(m,s)
            np.testing.assert_allclose(scores+code.assess(m,s,"flip"),1)
            np.testing.assert_allclose(code.assess(m,s,"silence"),.5)
            total,same,_,restored = game.binary(m,s)
            self.assertEqual((total,same),(992,512))
            self.assertAlmostEqual(restored,scores.mean())

    def test_four(self):
        d = self.four
        profiles = four.profile(d)
        self.assertEqual(game.coverage(d),(464,992))
        self.assertEqual([sum(len(set(row))==n for row in profiles) for n in (2,3,4)],[4,16,12])
        self.assertEqual(sum(four.exact(d,"fit")==1),11)
        for s in code.SPLITS:
            size = len(list(code.cases(s)))
            self.assertEqual(four.messages(d,s).shape,(32,8*size))
            np.testing.assert_array_equal(np.array(d["counts"][s]).sum(axis=2),
                                          np.full((32,4),size*size//4))
            self.assertTrue(np.all(four.exact(d,s)<=[game.ceiling(row) for row in profiles]))
        # Compare an independent explicit product with the aggregate counter.
        rng = np.random.default_rng(743)
        z = rng.normal(size=(128,2,1,4))
        counts = np.zeros((4,4),dtype=int)
        ys = [int(x>y) for _,x,y,_,_ in code.cases("pairs")]
        for i,a in enumerate(ys):
            for j,b in enumerate(ys):
                counts[2*a+b,np.argmax(z[i,0,0]+z[j,1,0])] += 1
        np.testing.assert_array_equal(counts,four.square(z,"pairs")[0])

    def test_probes(self):
        depths = []
        for word in range(24):
            qs,pool = game.active(word,8)
            self.assertEqual(pool.tolist(),[word])
            self.assertEqual(len(set(qs)),len(qs))
            depths.append(len(qs))
        self.assertCountEqual(depths,[4]*8+[5]*16)
        for cols in combinations(range(8),5):
            self.assertLess(len(set(map(tuple,game.ANSWERS[:,cols]))),24)
        self.assertEqual(len(set(map(tuple,game.ANSWERS[:,[0,1,2,4,5,6]]))),24)
        n,raw,stats = game.transfer(self.four,"pairs")
        self.assertEqual(n,132)
        self.assertAlmostEqual(raw,.52043383049)
        self.assertEqual(stats[5][0][0],1)
        self.assertAlmostEqual(stats[5][1][0],11/14)
        self.assertAlmostEqual(stats[5][0][1],stats[8][1][1])
        self.assertAlmostEqual(stats[5][0][1],.9974365234375)

    def test_snapshot(self):
        html = (code.joint.expr.base.ROOT / "web/index.html").read_text(encoding="utf-8")
        view = json.loads(re.search('id="ndData">(.*?)</script>',html,re.S)[1])
        self.assertEqual(view,game.snapshot(self.four))

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_web(self):
        js = """
const fs=require('fs'), assert=require('assert'),html=fs.readFileSync('web/index.html','utf8'),
      js=fs.readFileSync('web/app.js','utf8');
const els={}, element=()=>({children:[],append(x){this.children.push(x)},
    selectedIndex:0,setAttribute(name,v){this[name]=v}});
const $=id=>els[id]??=element(),document={createElement:element};
$('ndData').textContent=html.split('id="ndData">')[1].split('</script>')[0];
const teams=JSON.parse($('ndData').textContent);
eval(js.slice(js.indexOf('function showDictionary()'),js.indexOf('function showJoint()'))+
    ';showDictionary();showDictionary()');
const grid=$('ndGrid').children;
assert.equal(grid.length,20);
grid[1].onclick();
assert($('ndStatus').textContent.includes('переводов · 12'));
for(let i=0;i<12;i++)for(let j=0;j<12;j++){
  $('ndOld').selectedIndex=i;$('ndNew').selectedIndex=j;$('ndReset').onclick();
  let q=0;
  while(!$('ndAsk').disabled&&q<6){$('ndAsk').onclick();q++}
  assert(q===4||q===5);
  for(let m=0;m<4;m++){
    const mapped='ABCD'.indexOf(grid[5*m+3].textContent);
    assert.equal(teams[i].profile[m],teams[j].profile[mapped]);
  }
}
"""
        subprocess.run(["node"],input=js.encode(),check=True,cwd=code.joint.expr.base.ROOT)
