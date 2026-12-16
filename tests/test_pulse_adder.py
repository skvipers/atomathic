from itertools import product
import random
import unittest

from experiments.matter.formation import classify, prepare
from experiments.matter.inverter import frames
from experiments.matter.m_counter import block

from experiments.machines import pulse_adder as pa


class PulseAdderTest(unittest.TestCase):
    def test_microcode(self):
        self.assertEqual(pa.certificate(), (6,(18,18)))
        self.assertTrue(pa.variants())
        base = pa.fragment(0,0)
        masks = [{i for i,(p,q) in enumerate(zip(base,s)) if p!=q}
                 for s in (pa.fragment(1,0),pa.fragment(0,1),pa.fragment(1,1))]
        self.assertEqual(tuple(map(len,masks)), (4,18,22))
        self.assertFalse(masks[0]&masks[1])
        self.assertEqual(masks[0]|masks[1],masks[2])

    def test_all_small_horizontal(self):
        for n in range(1,5):
            for a,b in product(range(1<<n), repeat=2):
                for sub,c in ((False,0),(False,1),(True,0)):
                    self.assertEqual(pa.simulate(a,b,n,c,sub),a-b if sub else a+b+c)
                    if n<=2:
                        r = pa.experiment(a,b,n,c,sub)
                        self.assertEqual(r['answer'],a-b if sub else a+b+c)

    def test_random_positions_and_frozen_time(self):
        rng = random.Random(331521)
        for n in (1,2,4,6,8,11,12,16,24):
            a,b = (rng.randrange(1<<n) for _ in range(2))
            c = rng.getrandbits(1)
            seed = pa.seed(a,b,n,c)
            self.assertEqual((len(seed),seed.count('1')), (48*n+22,21*n+3))
            self.assertEqual(classify(seed)['escaped'],[])
            want = format(a+b+c, f'0{n+1}b')
            for h,row in enumerate(frames(seed,pa.first(n)+12)):
                if h>=pa.first(n):
                    self.assertEqual(pa.sampled(row,h,n,True),want)
                    if (h-pa.first(n))%6==0:
                        self.assertEqual(pa.sampled(row,h,n),want)
            if n<=12:
                x = pa.experiment(a,b,n,c)
                self.assertEqual(x['bits'],want)
                for j,stage in enumerate(x['stages']):
                    i = stage['arrival']
                    s,h = pa.local(a>>j&1,b>>j&1,i)
                    self.assertEqual((stage['trace'][-1],stage['outgoing']),
                                     (s,h.index('1')-12))
                    self.assertEqual(i,c if j==0 else x['stages'][j-1]['outgoing'])
                    for t,v in enumerate(stage['trace']):
                        self.assertEqual(v,block(stage['trace'][0],
                                         ('0'*i+'1'+'0'*16)[:t])[0])

    def test_first_frame_and_period(self):
        n = 4
        low, high = (frames(pa.seed(15,b,n),pa.first(n)+19) for b in (0,1))
        for h,(a,b) in enumerate(zip(low,high)):
            if h<pa.first(n):
                self.assertEqual(a.get(h,0),b.get(h,0))
            else:
                self.assertEqual(b.get(h,0)==1,(h-pa.first(n))%6==0)
            if h<pa.first(n) or (h-pa.first(n))%6:
                with self.assertRaises(ValueError):
                    pa.sampled(a,h,n)

    def test_inverse(self):
        for n in (3,7):
            for a,b,c in ((0,0,1),(1,3,1),((1<<n)-1,7,0)):
                answer,r = pa.cascade(a,b,n,c)
                initial,early = prepare(pa.seed(a,b,n,c)[:-4])
                self.assertFalse(early)
                # Full rectangular evolution without resetting a single seam.
                initial = initial.ljust(24*n+9,'0')  # prepare omits exterior zeros
                after,h = block(initial,pa.START[c][1::2]+'0'*(12*n+2))
                self.assertFalse(h.strip('0'))
                self.assertEqual(after,r)
                self.assertEqual(int(answer,2),a+b+c)
                for k in range(6):
                    self.assertEqual(pa.recover(block(r,'0'*k)[0],n,c),(a,b))
        self.assertEqual(pa.cascade(1,4,3,0),pa.cascade(0,4,3,1))

    def test_large_propagation(self):
        n = 1024
        bits,r = pa.cascade((1<<n)-1,1,n)
        self.assertEqual(bits,'1'+'0'*n)
        self.assertEqual(pa.recover(r,n),((1<<n)-1,1))

    def test_bad_arguments(self):
        for args in ((True,),(-1,),(1,2.0),(2,2,1),(1,2,13),(0,0,0),
                     (0,0,3,True),(1,2,4,2),(1,2,4,1,True),(0,0,1,0,1)):
            with self.assertRaises(ValueError):
                pa.experiment(*args)


if __name__ == '__main__':
    unittest.main()
