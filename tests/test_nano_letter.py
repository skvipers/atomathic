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
    from experiments.workspace import nano_letter as letter


@unittest.skipIf(np is None,"requires NumPy")
class LetterTests(unittest.TestCase):
    def test_payload(self):
        data = json.loads(letter.RESULT.read_bytes())
        self.assertEqual(letter.decode(data["actual"]),letter.LETTER)
        values = letter.encode(letter.LETTER)
        self.assertEqual(len(values),56)
        self.assertEqual(set(letter.inputs(values)),set(letter.CODES))
        self.assertEqual([letter.ALPHABET.index(" ".join(letter.d.stop.words(s)))
                          for s in data["late_flip"]],[i^1 for i in values])
        self.assertEqual(len(set(" ".join(letter.d.stop.words(s)) for s in data["silence"])),1)
        self.assertEqual(letter.metrics(data),{"free":[5,9,0],"fixed":[13,13,2]})
        packet = letter.signals(data["vectors"],letter.inputs(values))
        self.assertEqual(packet.shape,(56,3,1280))
        self.assertTrue(np.isfinite(packet).all())
        html = (letter.d.expr.base.ROOT / "web/index.html").read_text(encoding="utf-8")
        view = json.loads(re.search('id="nletterData">(.*?)</script>',html,re.S)[1])
        self.assertEqual(view,letter.snapshot(data))
        for text in ("","x","AB","Здравствуйте 👋",letter.LETTER):
            table = [view["table"][letter.CODES.index(row)] for row in letter.inputs(letter.encode(text))]
            self.assertEqual(letter.decode(table),text)
        with self.assertRaises(ValueError):
            letter.decode([letter.ALPHABET[0]])

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_web(self):
        js = """
const fs=require('fs'), assert=require('assert'),html=fs.readFileSync('web/index.html','utf8'),
      js=fs.readFileSync('web/app.js','utf8');
const els={}, element=()=>({children:[],append(x){this.children.push(x)},
    replaceChildren(...v){this.children=v}});
const $=id=>els[id]??=element(),document={createElement:element};
$('nletterData').textContent=html.split('id="nletterData">')[1].split('</script>')[0];
$('nletterNoise').textContent=html.split('id="nletterNoise">')[1].split('</script>')[0];
$('nletterText').value='Привет, Дим!';$('nletterIndex').value=1;$('nletterFlip').checked=false;
eval(js.slice(js.indexOf('function showLetter()'),js.indexOf('function showIntervention()'))+';showLetter()');
assert.equal($('nletterIndex').max,56);
$('nletterMode').value='drop/11/10';$('nletterMode').onchange();
assert.equal($('nletterDecoded').textContent,'Нравет, Дам!');
$('nletterCheck').checked=true;$('nletterCheck').onchange();
assert($('nletterAudit').textContent.includes('Отклонено · 4'));
$('nletterMode').value='bits/3';$('nletterMode').onchange();
assert.equal($('nletterDecoded').textContent,'Привет, Дим!');
$('nletterCheck').checked=false;
for(const s of ['Привет, Дим!', 'XYZ', 'Д', '👋', '']){
  $('nletterText').value=s;$('nletterText').oninput();
  assert.equal($('nletterDecoded').textContent,s);
  if(s){
    $('nletterFlip').checked=true;$('nletterFlip').onchange();
    assert.notEqual($('nletterDecoded').textContent,s);
  }
}
"""
        subprocess.run(["node"],input=js.encode(),check=True,cwd=letter.d.expr.base.ROOT)
