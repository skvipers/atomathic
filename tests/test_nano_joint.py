import json
import re
import shutil
import subprocess
import unittest
from itertools import permutations

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from experiments.workspace import nano_joint as joint, nano_roles as roles
    from experiments.workspace import nano_isolated as isolated, nano_route as route


def saved(module):
    return json.loads(module.RESULT.read_bytes())


@unittest.skipIf(np is None,"requires NumPy")
class JointTests(unittest.TestCase):
    def test_split(self):
        seen = set()
        for split in route.SPLITS:
            rows = list(route.cases(split))
            self.assertEqual(len(rows),448)
            for k,x,y,order,prompt in rows:
                self.assertNotIn(prompt,seen)
                seen.add(prompt)
                numbers = list(map(int,re.findall(r"\d+",prompt)))
                self.assertEqual(numbers,([y,x] if order else [x,y])+[1,0])
                self.assertNotEqual(x,y)
                if split in ("stories","both","extra","fresh"):
                    self.assertGreaterEqual(k,4)
                if split in ("numbers","both","extra","fresh"):
                    self.assertFalse({x,y}.intersection(isolated.GROUPS["train"]))
            self.assertEqual(sum(x>y for _,x,y,_,_ in rows),224)

    def test_controls(self):
        data = saved(joint)
        for i,c in enumerate(joint.letter.CODES):
            self.assertTrue(joint.letter.d.correct(c,data["receiver"]["full"][i]))
            for name,bit in [("silence",2),("no_local",1)]:
                table = data["receiver"][name]
                self.assertEqual(joint.letter.d.stop.words(table[i]),joint.letter.d.stop.words(table[i^bit]))
        for s,correct in zip(joint.SPLITS,[361,276,227,225]):
            stats = joint.evaluate(data,s)
            self.assertEqual(stats["oracle"]["correct"],3584)
            self.assertEqual(stats["hidden"]["correct"],8*correct)
            self.assertEqual(stats["flip"]["correct"],8*(448-correct))
            self.assertEqual(stats["digit"]["correct"],1792)
            for key in ("silence","no_local"):
                self.assertEqual(stats[key]["correct"],1792)
                self.assertEqual(stats[key]["complete"],0)
            self.assertTrue(all(not v["invalid"] for v in stats.values()))
            sent = {k:v for k,_,v in joint.channels(data,s)}
            for i in range(0,448,112):
                self.assertCountEqual(sent["hidden"][i:i+112],sent["shuffle"][i:i+112])

    def test_roles(self):
        data,other,rerun = saved(joint),saved(roles),saved(route)
        for s in joint.SPLITS:
            self.assertEqual(data["sent"][s]["hidden"],other[s]["last"])
        for s in roles.SPLITS:
            self.assertEqual(rerun[s]["given"],other[s]["roles"])
        self.assertEqual(roles.measures(other,"both")["roles"],[338,142,100,86,69,83])
        self.assertEqual(roles.measures(other,"extra")["roles"][0],307)
        rows = list(roles.cases("both"))
        h = np.array([[[1],[2],[3]]]*len(rows))
        features = dict(roles.features(rows,h))
        self.assertTrue(np.array_equal(features["roles"],route.ordered(h,np.array([r[3] for r in rows]))))
        np.testing.assert_array_equal(features["roles"][:2],[[1,2],[2,1]])

    def test_numbers(self):
        data = saved(isolated)
        self.assertEqual(data["unique_last_tokens"],90)
        self.assertEqual(len(isolated.GROUPS["shared"]),61)
        for key,nums in isolated.CALIBRATION.items():
            self.assertEqual(len(set(nums)),8)
            self.assertFalse(set(nums).intersection(isolated.GROUPS["shared"]))
            for bits in data["sent"][key].values():
                self.assertEqual(len(bits),90*89)
                self.assertEqual(set(bits),set("01"))
        table = data["sent"]["spread2"]["embedding"]
        self.assertEqual(isolated.measures(table,"shared")["all"],[3306,3660])
        self.assertEqual(isolated.measures(table,"shared")["near"],[146,256])
        raw = dict(zip(permutations(isolated.VALUES,2),data["sent"]["low"]["digits"]))
        for s in roles.SPLITS:
            expected = [int(raw[x,y]) for _,x,y,_,_ in roles.cases(s)]
            self.assertEqual(expected,saved(roles)[s]["digits"])

    def test_calibration(self):
        data = saved(route)
        self.assertEqual(route.measures(data,"fresh")["omi"][0],327)
        self.assertEqual(route.measures(data,"both")["order_omi"][-1],0)
        for split in route.SPLITS:
            for i,c in enumerate(route.calibrate(data,split)):
                self.assertEqual(c["total"],56*60)
                self.assertEqual(c["base"],30*route.measures(data,split)["omi"][2+i])
        self.assertEqual(route.calibrate(data,"both")[-1],
                         dict(total=3360,base=360,single=2490,paired=2490,flips=56))
        for split in ("both","fresh","extra"):
            for i,(_,_,_,order,_) in enumerate(route.cases(split)):
                mode = "omi" if data[split]["order_omi"][i]==order else "reversed"
                self.assertEqual(data[split][mode][i],data[split]["given"][i])

    def test_snapshot(self):
        html = (joint.expr.base.ROOT / "web/index.html").read_text(encoding="utf-8")
        view = json.loads(re.search('id="njData">(.*?)</script>',html,re.S)[1])
        self.assertEqual(view,json.loads(json.dumps(roles.snapshot(saved(joint),saved(roles),saved(route)))))

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_web(self):
        js = """
const fs=require('fs'), assert=require('assert'),html=fs.readFileSync('web/index.html','utf8'),
      js=fs.readFileSync('web/app.js','utf8');
const els={}, $=id=>els[id]??={selectedIndex:0,checked:false};
$('njData').textContent=html.split('id="njData">')[1].split('</script>')[0];
$('njStory').selectedIndex=3;$('njMethod').value='omi';
eval(js.slice(js.indexOf('function showJoint()'),js.indexOf('function showLetter()'))+';showJoint()');
assert($('njPrompt').textContent.startsWith('Пришло 13 человек. Вместимость зала 23.'));
assert($('njReading').textContent.includes('фактом 23, лимитом 13'));
assert($('njScore').textContent.includes('12 из 112'));
for(const reverse of [false,true]){
  $('njReverse').checked=reverse;
  for(let mode=0;mode<2;mode++)for(let opening=0;opening<4;opening++){
    $('njLocal').selectedIndex=mode;$('njStart').selectedIndex=opening;
    for(const [key,n] of Object.entries({omi:189,reversed:256,roles:338,last:225,order:224,
      digits:344,text:194,digit:224,shuffle:221,silence:224,oracle:448})){
      $('njMethod').value=key;$('njMethod').onchange();
      assert($('njScore').textContent.includes('— '+n+' из 448.'));
      if(key==='reversed'){
        assert($('njReading').textContent.includes('фактом 13, лимитом 23'));
        assert.equal($('njActual').textContent,$('njGoal').textContent);
        assert($('njScore').textContent.includes('83 из 112'));
      }
    }
  }
}
"""
        subprocess.run(["node"],input=js.encode(),check=True,cwd=joint.expr.base.ROOT)
