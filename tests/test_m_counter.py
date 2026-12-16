from itertools import product
import unittest

from experiments.matter import counter_search
from experiments.matter.inverter import frames, sweep
from experiments.matter import m_counter as mc
from experiments.matter.inverter import free_m


def reference(text):
    n = 0
    for i, c in enumerate(text):
        n += 1 if c == '(' else -1
        if n < 0:
            return False, i
    return (True, None) if n==0 else (False, len(text))


class MCounterTest(unittest.TestCase):
    def test_induction(self):
        self.assertEqual(mc.audit(), {'+': 18, '-': 18, '?': 30, 'even-': 24, 'even?': 36})
        self.assertTrue(mc.growth_certificate())
        self.assertTrue(mc.division_certificate())

    def test_minimality(self):
        proofs = counter_search.audit()
        self.assertEqual(proofs['?', True], 4997)
        self.assertIsNone(counter_search.shortest('?', 29)[0])
        self.assertIsNone(counter_search.shortest('-', 23, True)[0])

    def test_commands(self):
        for balanced in (False, True):
            for ops in product('+-?', repeat=5):
                d = mc.run(''.join(ops), balanced=balanced)
                val = 0
                for item, op in zip(d['rows'], ops):
                    pulse = 19 if op=='-' and balanced else 13
                    self.assertEqual(item['events'], [pulse] if op!='+' and val else [])
                    if op == '+':
                        val += 1
                    elif op == '-':
                        val = max(0, val-1)
                    self.assertEqual(item['value'], val)
        for balanced in (False, True):
            d = mc.run('?'*4+'-'*100+'?+-', initial=99, balanced=balanced)
            self.assertEqual(d['value'], 0)
            self.assertEqual(len(d['outputs']), 104)

    def test_brackets(self):
        for length in range(11):
            for chars in product('()', repeat=length):
                text = ''.join(chars)
                for balanced in (False, True):
                    d = mc.brackets(text, balanced)
                    self.assertEqual((d['accepted'], d['error']), reference(text))
                    # The finite control can work with the events alone.
                    self.assertEqual(mc.verdict(text, [{'events': r['events']} for r in d['rows']]),
                                     reference(text))

    def test_binary_tape(self):
        for length in range(5):
            for chars in product('()', repeat=length):
                for balanced in (False, True):
                    d = mc.brackets(''.join(chars), balanced)
                    seed = mc.horizontal_seed(d['inputs'])
                    self.assertNotIn('11', seed)
                    epoch = mc.BASE+d['duration']
                    end = epoch+len(d['state'])+24
                    row = list(frames(seed, end))[-1]
                    expected = {2*(mc.BASE+t)+1-end:1 for t in d['outputs']}
                    shift = d['rows'][-1]['shift']
                    for j in range(d['value']+1):
                        expected.update(free_m(4, shift+4*j, end, epoch))
                    self.assertEqual(row, expected)

    def test_growth(self):
        for gap in (12, 18, 30):
            s = mc.A
            for i in range(1, 21):
                for j in range(gap):
                    s, y = sweep(s, int(j==0))
                    self.assertEqual(y, 0)
                if i%2 == 0:
                    self.assertEqual(s, '0'*(i//2)+mc.A*(1+i//2))

    def test_division(self):
        for m in range(1, 82):
            q, r = divmod(m-1, 3)
            t, nodes, out = mc.divide(m)
            self.assertEqual(nodes, [(1+12*i, 0) for i in range(q+1)])
            self.assertEqual(out, tuple(6*q+x for x in [(), (8, 9, 10), (9, 10)][r]))
            self.assertEqual(t, 6*q+(5 if r==0 else 11))

    def test_lab(self):
        self.assertTrue(mc.experiment()['accepted'])
        self.assertEqual(mc.experiment('counter','?-+',3)['value'], 3)
        self.assertTrue(mc.experiment('brackets','')['accepted'])
        for args in (('brackets','()?'), ('counter',')'), ('counter',None),
                     ('counter','-'*33), ('counter','?',-1), ('brackets','',1),
                     ('counter','',0,1), ('x','')):
            with self.assertRaises(ValueError):
                mc.experiment(*args)
