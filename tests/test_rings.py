import unittest

from experiments.machines import five_bits
from experiments.machines.five_frames import expand
from experiments.matter.formation import prepare
from experiments.machines import ring_lab
from experiments.machines import ring_width
from experiments.machines import six_bits


class Rings(unittest.TestCase):
    def test_examples(self):
        self.assertTrue(ring_width.certificate())
        self.assertEqual(ring_width.critical(),({False:(12,88),True:(10,92)},
                         {(8,9):40,(8,8):32,(9,9):8,(7,10):8}))
        self.assertEqual(ring_width.orbit('001011'[::-1])[0],'001101')
        self.assertEqual(ring_width.ring6('10'),'8566793c3ad64ea0')
        for n in (7,8):
            cuts = list(ring_width.widths(n,ring_width.example(n),3))
            self.assertEqual(len(cuts),35 if n==7 else 56)
            self.assertEqual({q for suffix,q in cuts},{1<<(n-3)})

    def test_unique_pair(self):
        for mode,width in zip(ring_width.MODES,(7,12,12,10)):
            rule = ring_lab.signature(mode)
            info = ring_lab.experiment(rule=rule)
            self.assertEqual(info['width'],width)
            self.assertEqual(info['group'],'001011')
            self.assertEqual(info['twin'],'001101')
            self.assertEqual(info['answer'],int(mode[0]))
            self.assertEqual(info['reflection'],int(mode[1]))
            self.assertEqual(len(info['program']),6+(width>7))
            self.assertEqual(len(info['seed']),1500 if width<=7 else 1740)
            self.assertEqual(info['truth'],ring_width.example(6,mode))
            self.assertEqual(max(info['profile']),width)
            self.assertEqual(max(info['levels']),7)
            self.assertEqual(len(info['cuts']),15)

    def test_horizontal_rows(self):
        for mode in ring_width.MODES:
            rule = ring_lab.signature(mode)
            for word in ('001011','001101','100101','111111','000000'):
                exp = ring_lab.experiment(rule=rule,word=word)
                seed = exp['seed']
                self.assertEqual(prepare(seed),('',[len(seed)//2-1] if exp['answer'] else []))
        for n,L in ((5,616),(7,7500),(8,15900)):
            info,row = ring_lab.compiled(n,'')
            self.assertEqual(len(row),L)
            self.assertEqual(set(row)-set('01'),set('ABCDEFGH'[:n]+'abcdefgh'[:n]))
            for a in range(1<<n):
                w = f'{a:0{n}b}'
                value = ring_lab.experiment(n,word=w)
                self.assertEqual(value['answer'],int(info['truth'][a]))
                self.assertEqual(value['seed'],expand(row,dict(zip('ABCDEFGH',w))))
                self.assertEqual(value['reflection'],value['answer'])

    def test_general_tables(self):
        for h in ('ffffffffffffffff','0000000000000000','1234567890abcdef',
                  '4971bb52538fca28','8147302b1b4159de','8566793c3ad64ea0'):
            t = six_bits.from_hex(h)
            p = six_bits.program(t)
            width = max(five_bits.check_program('ABCDEF',t,p))
            self.assertLessEqual(width,7)
            self.assertLessEqual(len(p),7)
            self.assertTrue(list(six_bits.compatible(t)))
            for z in 'ABCDEF':
                q = six_bits.split(t,z)
                self.assertLessEqual(max(five_bits.check_program('ABCDEF',t,q)),7)
                self.assertLessEqual(len(q),13)
            script = ring_lab.branches('ABCDEF',t)
            self.assertLessEqual(max(five_bits.check_program('ABCDEF',t,script)),7)
        t = six_bits.from_hex('4971bb52538fca28')
        self.assertEqual(min(k for order,k in six_bits.cuts(t)),12)

    def test_no_hidden_choice(self):
        names = 'ABCDEF'
        rule = ring_lab.signature('10')
        info,literal = ring_lab.compiled(6,rule)
        for i,b in enumerate(names):
            changed = '0'*i+'1'+'0'*(5-i)
            a,c = [ring_lab.experiment(word=w,rule=rule)['seed'] for w in ('000000',changed)]
            self.assertEqual({j for j,(x,y) in enumerate(zip(a,c)) if x!=y},
                             {j for j,x in enumerate(literal) if x.upper()==b})

    def test_bounds(self):
        for args in (dict(n=4),dict(n=True),dict(word='011'),dict(word='012010'),
                     dict(rule='1'),dict(rule=[]),dict(rule='X'*14)):
            with self.assertRaises(ValueError):
                ring_lab.experiment(**args)
        with self.assertRaises(ValueError):
            six_bits.from_hex('11111111')
        with self.assertRaises(ValueError):
            six_bits.split('0'*64,'Z')


if __name__ == '__main__':
    unittest.main()
