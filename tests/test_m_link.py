from itertools import product
import unittest

from experiments.matter import m_link as m


def word(start,digits):
    return {start+i:int(v) for i,v in enumerate(digits) if v!='0'}


class LinkTests(unittest.TestCase):
    def test_direct_and(self):
        for p,(left,shape) in zip(m.PAIRS,[(55,'2100122'),(54,'222222'),(54,'222201'),(56,'2222')]):
            row = m.tape(p,38,61)[1][-1]
            self.assertEqual(row,word(91,'11022')|word(left,shape)|({40:1} if p=='11' else {}))
            self.assertEqual(m.experiment(p)['result'],str(int(p[0]) & int(p[1])))
            self.assertEqual(m.experiment(p,control=True)['result'],'0')

    def test_receiver_vs_full_tape(self):
        # Every 1..4 bit prefix at each of the six initial phases.
        for distance in range(30,42,2):
            h0 = 20+distance//2
            for b in product('01',repeat=4):
                bits = ''.join(b)
                rows = m.tape(bits,distance,h0+40)[1]
                state = m.PHASES[(h0-14)%6]
                for i in range(5):
                    h = h0+10*i
                    residue,out = m.process(state,bits[:i])
                    expected = word(h-len(residue)+1,residue)|{2*h0+s-h:1 for s in out}
                    self.assertEqual({x:v for x,v in rows[h].items() if x<=h},expected,(bits,i,distance))

    def test_search(self):
        self.assertEqual(m.clean_resets(),(11,[]))
        self.assertEqual(m.search_codes(),{'2100122'+'0'*18:[[m.SECOND[0]],[m.SECOND[1]]]})
        for p in m.PAIRS:
            self.assertEqual(m.process('20122',m.encode(p)),
                             ('2100122'+'0'*18,(63,) if p=='11' else ()))

    def test_repeated_gate(self):
        for count in (1,2):
            for operands in product(m.PAIRS,repeat=count):
                bits = ''.join(map(m.encode,operands))
                distance = 40+36*(count-1)
                start = 20+distance//2
                end = start+159*count
                _,rows = m.tape(bits,distance,end)
                _,control = m.tape(bits,distance,end,False)
                for h,(row,other) in enumerate(zip(rows,control)):
                    bound = max(h,9-h)
                    self.assertEqual({x:v for x,v in row.items() if x>bound},
                                     {x:v for x,v in other.items() if x>bound})
                for k in range(1,count+1):
                    h = start+159*k
                    edge = h-18*k
                    expected = word(edge-4,'20122')
                    for i,p in enumerate(operands[:k]):
                        if p=='11':
                            expected[2*start+63+300*i-h]=1
                    self.assertEqual({x:v for x,v in rows[h].items() if x<=edge},expected)
                sender = word(end+distance-30*count-4,'20122')
                self.assertEqual(rows[-1],expected|sender)
                self.assertEqual(m.experiment(*operands,encoded=True)['result'],
                                 ''.join(str(int(p=='11')) for p in operands))

    def test_validation(self):
        for args in [dict(first='1'),dict(second='00'),dict(encoded=1),dict(control=0)]:
            with self.assertRaises(ValueError):
                m.experiment(**args)
