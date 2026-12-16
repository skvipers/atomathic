from itertools import product
import unittest

from experiments.matter import catalyst
from experiments.matter import inverter as n
from experiments.matter import m_link as m


def cells(x,digits):
    return {x+i:int(v) for i,v in enumerate(digits) if v!='0'}


class InverterTests(unittest.TestCase):
    def test_unmodified_link(self):
        for bits in m.PAIRS:
            word = ''.join(m.encode('11' if x=='1' else '00') for x in bits)
            inner = catalyst.starting_word(catalyst.setup('bits',word,1)[0])
            seed = '1000000001'+'0'*128+'1000000001'+'0'*66+inner
            row = list(n.frames(seed,457))[-1]
            residue = [cells(451,'2100122'),cells(450,'2222'),{}][bits.count('1')]
            self.assertEqual(row,residue|cells(553,'2100122')|cells(605,'2100122'))
            control = list(n.frames('0'*10+seed[10:],457))[-1]
            self.assertEqual([x for x in (317-457,617-457) if x in control],
                             [317+300*i-457 for i,b in enumerate(bits) if b=='1'])

    def test_search_and_certificate(self):
        self.assertEqual(n.find_clock(),('221',n.CLOCK))
        for p in m.PAIRS:
            middle,signals,last,out = n.certificate(p)
            self.assertEqual(middle,'0'*27+'2202')
            self.assertEqual(signals,((31,) if p=='11' else ())+n.REFERENCES)
            self.assertEqual(last,'0000221')
            self.assertEqual(out,() if p=='11' else (403,))

    def test_bounds_for_concatenation(self):
        for p in m.PAIRS:
            word = m.encode(p)+n.CLOCK
            seeds = [10*i+j for i,b in enumerate(word)
                     for j in ((1,5) if b=='1' else (4,6))]
            for state,delay,limit,signals in (
                    ('202',53,58,seeds),
                    ('2202',27,31,[10*i for i,b in enumerate(word) if b=='1']),
                    ('221',4,10,n.certificate(p)[1])):
                row = state
                for u in range(530):
                    row,_ = n.sweep(row,int(u in signals))
                    self.assertLessEqual(len(row),limit)
                self.assertEqual(row,'0'*delay+state)
        self.assertEqual(n.feed('202',(1,5),10),('0202',(6,)))
        self.assertEqual(n.feed('202',(4,6),10),('0202',()))

    def test_references(self):
        correct,reset = [],[]
        for mask in range(16):
            ref = [x for i,x in enumerate(n.REFERENCES) if mask>>i&1]
            a,b = [n.feed('221',ref+data) for data in ([],[31])]
            if a[1]==(403,) and b[1]==():
                correct.append(mask)
                if a[0]==b[0]:
                    reset.append(mask)
        self.assertEqual(correct,[3,7,11,15])
        self.assertEqual(reset,[15])
        for bit in '01':
            for refs in (0,2,4):
                d = n.experiment(bit,refs=refs)
                self.assertEqual(d['result'],str(int(refs>0 and bit=='0')))

    def test_full_tape(self):
        for k in (1,2):
            for operands in product(m.PAIRS,repeat=k):
                seed,t,_ = n.layout(operands)
                h = t+534*k
                rows = list(n.frames(seed,h))
                expected = (cells(641,'2100122')|cells(676,'2222')|cells(745,'1101022')
                            if k==1 else
                            cells(1251,'2100122')|cells(1299,'11022')|cells(1426,'222222'))
                for i,p in enumerate(operands):
                    if p!='11':
                        expected[2*t+807+1060*i-h]=1
                self.assertEqual(rows[-1],expected,operands)
                # Read every incoming diagonal before it enters the last M.
                observed = [j for j in range(530*k) if rows[t+j].get(t+j+1)]
                self.assertEqual(observed,[530*i+j for i,p in enumerate(operands)
                                           for j in n.certificate(p)[1]])
                if k==1:
                    self.assertEqual(rows,list(catalyst.cells(seed,h)))
                    self.assertEqual(n.experiment(*operands,control=True)['result'],'0')

    def test_validation(self):
        for args in [dict(first='2'),dict(first='1',second='11'),dict(refs=1),
                     dict(first='11',refs=2),dict(control=1)]:
            with self.assertRaises(ValueError):
                n.experiment(**args)
