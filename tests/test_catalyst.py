from itertools import product
import unittest

from experiments.matter import catalyst as c
from experiments.models import evolution


class CatalystTests(unittest.TestCase):
    def test_search(self):
        self.assertEqual(c.search(),{(3,11):(16,), (9,13):()})

    def test_all_messages(self):
        for size in range(1,9):
            for word in product('01',repeat=size):
                bits = ''.join(word)
                incoming,end,_,_ = c.setup('bits',bits,1)
                seed = c.starting_word(incoming)
                rows = list(c.cells(seed,end))
                for k in range(size+1):
                    h = 14+11*k
                    expected = c.molecule(14+9*k)
                    expected.update({x-h:1 for x in incoming[2*k:]})
                    expected.update({41+20*i-h:1 for i in range(k) if bits[i]=='1'})
                    self.assertEqual(rows[h],expected,(bits,h))
                self.assertEqual(c.experiment(bits=bits)['result'],bits)

    def test_seven_and_tails(self):
        # The eighth incoming unit is still independent at the block boundary.
        seven,eight = [list(c.cells(c.starting_word(c.setup('seven','',n)[0]),48))
                       for n in (7,8)]
        for h,row in enumerate(seven):
            self.assertLess(max(row),87-h-1)
            self.assertEqual(eight[h],row|{87-h:1})
        # Positions measured from the first M at h = 14, for every possible tail.
        for n in range(1,36):
            q,r = divmod(n,7)
            incoming,h,_,_ = c.setup('seven','',n)
            rows = list(c.cells(c.starting_word(incoming),h+12))
            x = 22*q
            expected = c.molecule(x+(14,15,23,23,24,0,35)[r])
            if r==1:
                expected[x+17]=1
            if r==5:
                expected={x+28:1}
            for t in (h,h+6,h+12):
                final = {i+t-h:v for i,v in expected.items()}
                final.update({41+56*i-t:1 for i in range(q+int(r>=2))})
                self.assertEqual(rows[t],final,n)

    def test_absorption(self):
        incoming,h,_,_ = c.setup('absorb','',64)
        rows = list(c.cells(c.starting_word(incoming),h))
        for k in range(65):
            t = 14+3*k
            self.assertEqual(rows[t],c.molecule(14+k)|{i-t:1 for i in incoming[k:]})

    def test_controls(self):
        for mode in ('absorb','seven','bits'):
            for count in (1,7,21):
                d = c.experiment(mode,'0101',count,True)
                self.assertEqual(d['outcome'],'free')
                self.assertEqual(d['outputs'],[])
                for row in d['rows']:
                    self.assertEqual(row.count('1'),d['inputs'])
                self.assertEqual(d['rows'][-1],d['rows'][0].lstrip('0').ljust(len(d['rows'][0]),'0'))
        for bit in '01':
            d = c.experiment(bits=bit)
            for row,reference in zip(d['rows'][::2],evolution.simulate(c.CODE,d['seed'],12)):
                self.assertEqual(row,''.join(map(str,reference[26:26+len(row)])))

    def test_invalid(self):
        for args in [dict(count=True),dict(count=22),dict(mode='bad'),dict(bits=''),
                     dict(bits='2'),dict(bits='0'*9),dict(control=1)]:
            with self.assertRaises(ValueError):
                c.experiment(**args)
