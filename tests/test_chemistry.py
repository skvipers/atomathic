import json
import unittest

from experiments.matter import chemistry as c
from experiments.models import evolution
from experiments.models import worlds


class ChemistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(c.CATALOG.read_text(encoding="utf-8"))
        cls.code = c.MOLECULE+'-'+c.MOLECULE

    def test_inventory(self):
        for code in ('211-210','231-231','312-312','000-000','210-231'):
            cycles,_ = c.inventory(code)
            self.assertEqual(sorted([p['dx'],*p['phases']] for p in cycles if not p['split']),
                             sorted(self.data['catalog'].get(code,[])))
        self.assertTrue(all(abs(p[0])==2*(len(p)-1)
                            for ps in self.data['catalog'].values() for p in ps if p[0]))

    def test_opposing(self):
        catalog = self.data['catalog']
        self.assertEqual(c.collisions(catalog),self.data['binary'])
        self.assertEqual(self.data['binary'],dict(changed=24,
            outcomes={'empty':8,'pass':40,'left':16,'right':16,'other':4}))
        for i,(code,a,b) in enumerate(c.meetings(catalog)):
            for gap in (12,14):
                d = c.experiment(pair=i,gap=gap)
                self.assertEqual(d['outcome'],c.binary_collision(code,a,b,gap+4))
                bits = worlds.line(code,d['seed'],12)
                rows = list(c.trajectory(code,d['seed'],24))
                self.assertEqual([worlds.encode(''.join(map(str,row))) for row in rows[::2]],list(bits))

    def test_trails(self):
        examples = {
            '210-231': (12,4,lambda k:'0100'*k+'011'),
            '210-312': (12,5,lambda k:'011'+'0001'*k),
            '231-210': (14,5,lambda k:'0100'*k+'01001'),
            '312-210': (14,6,lambda k:'01001'+'0001'*k),
        }
        for code,a,b in c.meetings(self.data['catalog']):
            if code in examples:
                gap,t0,word = examples[code]
                rows = list(worlds.line(code,c.text(a|b<<gap),80))[t0:]
                for k,row in enumerate(rows):
                    self.assertEqual(c.offset(row),c.offset(rows[0])-2*k)
                    self.assertEqual(c.text(c.shape(row)),word(k))

    def test_ternary_scan(self):
        stats = c.ternary_scan()
        self.assertEqual(stats['longest'],[c.MOLECULE])
        self.assertEqual(stats['periods'],{1:1002,2:274,3:29,6:1})
        self.assertEqual(c.molecule_cycle(c.MOLECULE)[:2],(4,6))

    def test_second_collision(self):
        outcomes = ['empty','right','molecule','molecule','both','molecule']
        for n in range(18):
            d = c.experiment(n=n)
            self.assertEqual(d['outcome'],outcomes[n%6])
            seed = c.reaction(n)
            ticks = 36
            continuous = list(c.trajectory(self.code,seed,2*ticks))
            if len(seed)<=48:
                self.assertEqual(continuous[::2],list(evolution.simulate(self.code,seed,ticks)))
            prepared = '000002222'+'0'*(6+2*n)+'1'+'0'*8
            control = list(c.trajectory(self.code,prepared,2*ticks))
            self.assertEqual(continuous[8:],control[:-8])
            for h in range(18+n,2*ticks-5):
                self.assertEqual(continuous[h+6],c.translate(continuous[h],6))
        self.assertEqual(c.experiment(n=None)['outcome'],'molecule')

    def test_bad_parameters(self):
        for kw in [dict(n=True),dict(n=-1),dict(n=18),dict(pair=42),dict(gap=13)]:
            with self.assertRaises(ValueError):
                c.experiment(**kw)
