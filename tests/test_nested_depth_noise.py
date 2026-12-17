from itertools import chain, product
from random import Random
import unittest

from experiments.logic import nested_depth_noise as noise, nested_observer as obs
from experiments.logic import nested_decode_check as direct


def weights(word,source,losses,flips,insertions):
    """Enumerate possible weights by operating on the source one symbol at a time."""
    states = {(0,0):1}
    for i in range(source):
        b = word[i%len(word)]
        new = {}
        for (d,e),mask in states.items():
            new[d,e] = new.get((d,e),0)|(mask<<b)
            if d<losses:
                new[d+1,e] = new.get((d+1,e),0)|mask
            if e<flips:
                new[d,e+1] = new.get((d,e+1),0)|(mask<<(1-b))
        states = new
    possible = 0
    for (d,e),mask in states.items():
        if d==losses:
            for i in range(insertions+1):
                possible |= mask<<i
    return possible


class NoisyDepthTests(unittest.TestCase):
    def test_all_word_weights(self):
        for d,e,i in product(range(2),repeat=3):
            model = noise.Counter(2,d,e,i)
            for depth in (1,2):
                size = obs.period(depth)
                all_weights = 0
                for word in product((0,1),repeat=size):
                    if sum(word)%2==0:
                        continue
                    for a in range(d+1):
                        for b in range(i+1):
                            for n in {model.emitted,model.received+a-b}:
                                all_weights |= weights(word,n,a,e,b)
                for weight in range(model.emitted+i+1):
                    if all_weights>>weight&1:
                        self.assertEqual(model.depth(weight),depth)

    def test_all_small_physical_starts(self):
        drop = noise.Counter(2,losses=1)
        flip = noise.Counter(2,flips=1)
        extra = noise.Counter(2,insertions=1)
        for depth in (1,2):
            n = 1<<depth
            for bits in product(range(2),repeat=3*n-2):
                tree = direct.start(depth,bits[:n-1],bits[n-1:2*n-2],bits[2*n-2:])
                v = direct.observe(tree,flip.received)
                for j in range(drop.emitted):
                    self.assertEqual(drop.read(v[:j]+v[j+1:]),depth)
                for j in range(flip.received):
                    v[j] ^= 1
                    self.assertEqual(flip.read(v),depth)
                    v[j] ^= 1
                for j in range(extra.received):
                    for b in (0,1):
                        self.assertEqual(extra.read(chain(v[:j],(b,),v[j:])),depth)

    def test_explicit_collisions(self):
        for high in range(2,6):
            for d,e,i in product(range(3),repeat=3):
                model = noise.Counter(high,d,e,i)
                for low in range(1,high):
                    small,large,received = model.collision(low)
                    self.assertEqual((len(small),len(large)),(obs.period(low),obs.period(high)))
                    self.assertEqual(len(received),model.received-1)
        self.assertEqual(noise.Counter(7,losses=1).received,511)
        self.assertEqual(noise.Counter(7,insertions=1).received,513)
        self.assertEqual(noise.Counter(7,flips=1).received,768)

    def test_random_scattered_edits(self):
        rng = Random(791)
        for d in range(1,8):
            model = noise.Counter(7,3,2,4)
            n = 1<<d
            tree = direct.start(d,rng.choices([0,1],k=n-1),rng.choices([0,1],k=n-1),
                                rng.choices([0,1],k=n))
            data = direct.observe(tree,model.emitted)
            for a,b,c in product(range(4),range(3),range(5)):
                v = list(data)
                for _ in range(a):
                    v.pop(rng.randrange(len(v)))
                for j in rng.sample(range(len(v)),b):
                    v[j] ^= 1
                for _ in range(c):
                    v.insert(rng.randrange(len(v)+1),rng.randrange(2))
                self.assertEqual(model.depth(sum(v)),d)
                self.assertEqual(model.read(chain(v,obs.observe(tree,12))),d)
                # Recreate the stream prefix for the next trial from this phase.
                data = direct.observe(tree,model.emitted)

    def test_large_sums_and_validation(self):
        model = noise.Counter(1000,5,7,9)
        for d in (1,2,500,999,1000):
            w = ((1<<d)-1)<<(1000-d)
            for shift in range(-12,17):
                self.assertEqual(model.depth(w*model.copies+shift),d)
        for args in [(1,),(2,-1),(2,0,False),(2,1,1,-1)]:
            with self.assertRaises(ValueError):
                noise.Counter(*args)
        for data in ((0,1),(3,),[0]*8):
            with self.assertRaises(ValueError):
                noise.Counter(2).read(data)


if __name__=="__main__":
    unittest.main()
