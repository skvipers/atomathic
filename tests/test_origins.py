"""Small reproducible probes for R231 and R234."""
from itertools import product
from math import comb, isqrt
import unittest

from experiments.models import worlds


def cascade(n):
    row = [1]
    for _ in range(n):
        row = [1] + [(x+y) % n for x,y in zip(row,row[1:])] + [1]
    return row


def positions(code, seed, ticks):
    pad = 2*ticks+2
    return [[i-pad for i in range(state.bit_length()) if state >> i & 1]
            for state in worlds.line(code,seed,ticks)]


class OriginsTests(unittest.TestCase):
    def test_first_survivor(self):
        for n in range(2,257):
            row = cascade(n)
            self.assertEqual(row,[comb(n,k)%n for k in range(n+1)])
            p = next((k for k in range(2,isqrt(n)+1) if n%k==0),n)
            i = next(k for k in range(1,n+1) if row[k])
            self.assertEqual((i,row[i]),(p,n//p))

    def test_single_cell_motion(self):
        codes = [a+'-'+b for a,b in product(worlds.MAPS,repeat=2)]
        moving = {c for c in codes if positions(c,'1',1)[1]==[2]
                  and positions(c,'01',1)[1]==[-1]}
        self.assertEqual(moving,{f'21{i}-21{j}' for i,j in product(range(4),repeat=2)})

    def test_second_collision(self):
        self.assertEqual(positions('211-210','100001000001',4),
                         [[0,5,11],[2,3,9],[4,7],[],[]])
        self.assertEqual(positions('211-210','10000100000001',4),
                         [[0,5,13],[2,3,11],[4,9],[6,7],[8]])
