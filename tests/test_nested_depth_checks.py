from itertools import product
from random import Random
import unittest

from experiments.logic import nested_depth_memory as mem, nested_observer as obs


def segments(machine,bits):
    start = 0
    for j in range(1,machine.channel.maximum+1):
        end = machine.cut(j)
        yield bits[start:end]
        start = end


def witnesses(c,depth,last):
    """Two genuine runs of different depths with only their last reply different."""
    p = obs.period(depth)
    small = bytes([1-last])+bytes(p-2)+bytes([last])
    large = small*(c.length//p)
    words = (small,large[:-1]+bytes([1-last]))
    for j,word in enumerate(words):
        tree = obs.from_word(word)
        out = bytearray()
        for t,b in enumerate(obs.observe(tree,c.emitted),1):
            if t%c.length:
                out.append(b)
                continue
            r = t//c.length-1-c.losses
            if r<0:
                continue
            if r<2*c.flips:
                out.append(b^(r//c.flips==j))
            elif t==c.emitted:
                out.append(b)
            else:
                out.extend((0,1))
        yield bytes(out)


class CheckpointTests(unittest.TestCase):
    def test_last_bit_witnesses(self):
        for h in range(2,7):
            for d,e,i in product(range(2),repeat=3):
                c = mem.Counter(h,d,e,i)
                machine = mem.Checkpoints(c)
                states = set()
                for depth,last in product(range(1,h),(0,1)):
                    a,b = witnesses(c,depth,last)
                    self.assertEqual(len(a),c.received)
                    self.assertEqual(a[:-1],b[:-1])
                    self.assertEqual((a[-1],b[-1]),(last,1-last))
                    state = 0
                    for t,bit in enumerate(a[:-1],1):
                        state = machine.step(state,t,bit)
                    states.add(state)
                    self.assertEqual(machine.step(state,c.received,last),depth-1)
                    self.assertEqual(machine.step(state,c.received,1-last),h-1)
                self.assertEqual(len(states),2*(h-1))

    def test_chronological_and_shuffled_segments(self):
        rng = Random(811)
        for h in (2,4,7):
            for d,e,i in ((0,0,0),(1,0,0),(0,1,0),(0,0,1),(3,2,4)):
                c = mem.Counter(h,d,e,i)
                machine = mem.Checkpoints(c)
                for depth in range(1,h+1):
                    word = rng.choices((0,1),k=obs.period(depth)-1)
                    word.append(1-sum(word)%2)
                    tree = obs.from_word(word)
                    source = list(obs.observe(tree,c.emitted+i+d))
                    for a,b,f in product(range(d+1),range(e+1),range(i+1)):
                        bits = source.copy()
                        for _ in range(a):
                            bits.pop(rng.randrange(len(bits)))
                        for idx in rng.sample(range(len(bits)),b):
                            bits[idx] ^= 1
                        for _ in range(f):
                            bits.insert(rng.randrange(len(bits)+1),rng.randrange(2))
                        self.assertEqual(machine.read(bits),depth)
                        mixed = []
                        for chunk in segments(machine,bits):
                            rng.shuffle(chunk)
                            mixed.extend(chunk)
                        self.assertEqual(len(mixed),c.received)
                        self.assertEqual(machine.read(mixed),depth)
                        if c.copies==1:
                            self.assertEqual(mem.Ordered(h).read(mixed),depth)

    def test_exhaustive_checkpoint_residues(self):
        # For a true depth D the only constrained cuts are j >= D.
        # Enumerate every allowed shift of each constrained count.
        for h in range(2,9):
            for d,e,i in product(range(3),repeat=3):
                machine = mem.Checkpoints(mem.Counter(h,d,e,i))
                q = machine.channel.copies
                for j in range(1,h+1):
                    for odd,shift in product((0,1),range(-d-e,i+e+1)):
                        residue = (q*(4+odd)+shift)%(2*q)
                        state = machine.step(residue,machine.cut(j),0)
                        expected = j-1 if odd else 0
                        self.assertLess(state,machine.states)
                        if j<h:
                            self.assertEqual(state,expected*2*q+residue)
                        else:
                            self.assertEqual(state,expected)

    def test_controls(self):
        c = mem.Counter(40,1)
        self.assertEqual(mem.Checkpoints(c).states,156)
        self.assertEqual(mem.Shuffled(c).states,1<<40)
        machine = mem.Checkpoints(c)
        with self.assertRaises(ValueError):
            machine.read([0,1])
        for scale in (0,-1,41,None):
            with self.assertRaises(ValueError):
                machine.cut(scale)
        for args in ((0,0,0),(0,1,3),(machine.states,1,0)):
            with self.assertRaises(ValueError):
                machine.step(*args)


if __name__=="__main__":
    unittest.main()
