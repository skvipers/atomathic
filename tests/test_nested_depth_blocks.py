from fractions import Fraction
from itertools import product
from math import prod
from random import Random
import unittest

from experiments.logic import nested_depth_blocks as blocks, nested_observer as obs


class BlockTests(unittest.TestCase):
    def test_compressed_physical_streams(self):
        rng = Random(812)
        for h in range(2,8):
            for d in range(1,h+1):
                word = rng.choices((0,1),k=obs.period(d)-1)
                word.append(1-sum(word)%2)
                tree = obs.from_word(word)
                raw = list(obs.observe(tree,obs.period(h)))
                for g in range(1,h+1):
                    size = 2<<g
                    chunks = [raw[i:i+size] for i in range(0,len(raw),size)]
                    for chunk in chunks:
                        rng.shuffle(chunk)
                    for method in ("direct","two","balanced"):
                        self.assertEqual(blocks.general_recover(h,g,map(sum,chunks),method),d)
                    if d<=g:
                        self.assertEqual(len(set(map(sum,chunks))),1)
                    else:
                        self.assertEqual(sum(map(sum,chunks[:1<<(d-g)]))%2,1)

    def test_lower_bound_pairs(self):
        for h in range(2,9):
            for g in range(1,h+1):
                s = 1<<(g-1)
                low,high = blocks.bounds(h,g)
                self.assertLessEqual(low,high)
                for delta in range(1,s):
                    w = s+delta
                    d = g-blocks.order(w)
                    self.assertGreater(d,1)
                    self.assertEqual(blocks.general_recover(h,g,[w]*(1<<(h-g)),"direct"),d)
        self.assertEqual(blocks.bounds(40,39),(21,38))
        self.assertEqual(blocks.bounds(40,38),(11,37))
        self.assertEqual(blocks.two_blocks(40,39)[0],21)
        self.assertEqual(blocks.bounds(40,40),(39,39))

    def test_equal_increments_and_tie_breaks(self):
        for widths in ((1,1),(2,2),(2,3),(3,2),(3,3),(4,2),(4,3),(2,2,2)):
            choices = [tuple(product(range(1,w+1),repeat=prod(widths)//w)) for w in widths]
            for rows in product(*choices):
                group = blocks.equal_increments(rows,widths)
                self.assertEqual(len(group),len(rows))
                sums = {sum(row[x:y]) for (x,y),row in zip(group,rows)}
                self.assertEqual(len(sums),1)
                self.assertNotIn(0,sums)
        rng = Random(817)
        for widths in ((3,4,5,6),(5,5,5,5),(2,3,7,9,4)):
            for _ in range(32):
                rows = [rng.choices(range(1,w+1),k=prod(widths)//w) for w in widths]
                group = blocks.equal_increments(rows,widths)
                self.assertEqual(len({sum(row[x:y]) for (x,y),row in zip(group,rows)}),1)

    def test_explicit_clocked_counterexamples(self):
        rng = Random(817)
        for h,g,k in ((5,4,2),(7,6,3),(8,6,2)):
            w = 1<<k
            table = [rng.choices(range(w),k=2*w) for _ in range(1+(2<<h))]
            for step in (lambda s,t,b:table[t][2*s+b],
                         lambda s,t,b:(s+b)%w,
                         lambda s,t,b:(s+b)%(w-2*(t//17%(w//2)))):
                a,b = blocks.counterexample(h,g,k,step)
                def play(data):
                    state = 0
                    for t,bit in enumerate(data,1):
                        state = step(state,t,bit)
                    return state
                self.assertEqual(play(a),play(b))
                self.assertEqual(len(a),2<<h)
                self.assertEqual(len(b),2<<h)
                self.assertEqual(sum(a),1<<(h-1))
                self.assertGreater(sum(b),sum(a))
                if sum(b)%2==0:
                    seq = [sum(b[i:i+(2<<g)]) for i in range(0,len(b),2<<g)]
                    self.assertEqual(len(set(seq)),1)
                    self.assertLess(seq[0],1<<g)
                    self.assertGreater(g-blocks.order(seq[0]),1)

    def test_digit_groups(self):
        for g in range(3,14):
            for j in range(g-1):
                b = min(3,g-1-j)
                group = blocks.Digits(g,j,b,(37,41,43))
                for x in range(1,2<<(g-j)):
                    residue = group.read(x<<j)
                    self.assertEqual((residue*prod(group.moduli)+x)%(1<<b),0)
        for args in ((4,0,4,(3,)),(7,1,1,(4,)),(7,1,1,(9,15)),(10,2,1,(3,5))):
            with self.assertRaises(ValueError):
                blocks.Digits(*args)

    def test_general_plans(self):
        rng = Random(813)
        for h,g in ((15,14),(28,22),(40,35),(40,39),(60,52)):
            budget,groups = blocks.balanced(h,g)
            self.assertLessEqual(sum(len(s.moduli) for s in groups),1<<(h-g))
            self.assertLessEqual(budget,blocks.bounds(h,g)[1])
            for d in range(1,h+1):
                if d<=g:
                    w = rng.randrange(1,2<<d,2)<<(g-d)
                    data = [w]*(1<<(h-g))
                else:
                    part = rng.choices(range(2<<g),k=(1<<(d-g))-1)
                    part.append(1-sum(part)%2)
                    data = part*(1<<(h-d))
                for method in ("direct","two","balanced"):
                    self.assertEqual(blocks.general_recover(h,g,data,method),d)
        self.assertEqual(blocks.balanced(40,35)[0],13)

    def test_40_rounding_and_short_table(self):
        self.assertEqual(len(blocks.SCHEDULE),29)
        self.assertEqual(max(group.error() for group in blocks.GROUPS),Fraction(1646,1677))
        for x in range(1,128):
            if x==64:
                continue
            t = (blocks.SEEDS[x%17]+x*pow(17,-1,31))%31
            self.assertEqual(blocks.TAIL[t],blocks.order(x))
            self.assertEqual(blocks.recover([x<<29]*32),6-blocks.order(x))
        self.assertEqual(list(blocks.widths()),[
            128,102,112,128,118,122,126,108,114,118,122,126,108,116,120,128,
            126,116,120,124,128,110,118,122,126,120,124,128,124,128,120,128,40])

    def test_40_true_depths(self):
        rng = Random(814)
        for d in range(1,41):
            for _ in range(120):
                if d<=35:
                    part = [rng.randrange(1,2<<d,2)<<(35-d)]
                else:
                    part = rng.choices(range(1<<36),k=(1<<(d-35))-1)
                    part.append(1-sum(part)%2)
                data = part*(32//len(part))
                self.assertEqual(blocks.recover(data),d)
        for d in range(1,36):
            for x in (1,(2<<d)-1):
                data = [x<<(35-d)]*32
                self.assertEqual(blocks.recover(data),d)
                # Change one arbitrary bit at the end. The same prefix now belongs to H.
                data[-1] += 1
                self.assertEqual(blocks.recover(data),40)

    def test_counting_is_single_bit_streaming(self):
        rng = Random(815)
        for w in (1,64,256,1<<29,97<<29):
            state = blocks.START
            for k in range(1,33):
                direct = blocks.accumulate(k,state,w)
                data = rng.choices((0,1),k=25)
                state = blocks.accumulate(k,state,w)
                for b in data:
                    state = blocks.accumulate(k,state,b)
                self.assertEqual(state,blocks.accumulate(k,direct,sum(data)))
                state = blocks.close(k,direct)
        for h,g in ((1,1),(3,4),(2,0),(2,None)):
            with self.assertRaises(ValueError):
                blocks.bounds(h,g)
        with self.assertRaises(ValueError):
            blocks.recover([1]*31)
        with self.assertRaises(ValueError):
            blocks.recover([(1<<36)+1])


if __name__=="__main__":
    unittest.main()
