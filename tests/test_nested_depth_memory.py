from itertools import product, combinations, cycle
from random import Random
import unittest

from experiments.logic import nested_depth_memory as memory, nested_observer as obs


class MemoryTests(unittest.TestCase):
    def test_shuffled_all_weights(self):
        for h in range(2,7):
            for d,e,i in product(range(2),repeat=3):
                c = memory.Counter(h,d,e,i)
                machine = memory.Shuffled(c)
                for w in range(1,c.length):
                    if w==c.length//2:
                        continue
                    target = h-((w&-w).bit_length()-1)
                    for shift in range(-d-e,i+e+1):
                        total = w*c.copies+shift
                        self.assertEqual(machine.decode(total%machine.states),target)
                        if h<=3:
                            stream = bytes(c.received-total)+bytes([1])*total
                            self.assertEqual(machine.read(stream),target)
                for x,y in combinations(range(machine.states),2):
                    s = machine.distinguish(x,y)
                    self.assertTrue(0<=s<=c.received-machine.states+1)
                    self.assertEqual(c.depth(x+s),1)
                    self.assertNotEqual(c.depth(y+s),1)

    def test_ordered_all_words(self):
        for h in range(2,5):
            ordered = memory.Ordered(h)
            for d in range(1,min(3,h)+1):
                p = obs.period(d)
                for v in product(range(2),repeat=p):
                    if sum(v)%2:
                        self.assertEqual(ordered.read(v*(ordered.length//p)),d)

    def test_necessary_states(self):
        for h in range(2,9):
            machine = memory.Ordered(h)
            examples = list(machine.witnesses())
            self.assertEqual(len(examples),machine.states)
            states = []
            for d,word in examples:
                prefix = word[:-1]
                state = 0
                for t,b in enumerate(prefix,1):
                    state = machine.step(state,t,b)
                states.append(state)
                self.assertEqual(machine.step(state,machine.length,word[-1])+1,d)
                self.assertEqual(machine.step(state,machine.length,1-word[-1])+1,h)
                self.assertEqual(sum(prefix)%2,word[-1])
                # R722 supplies a real depth-H start for every toggled completion.
                flipped = prefix+bytes([1-word[-1]])
                tree = obs.from_word(flipped)
                self.assertEqual(bytes(obs.observe(tree,len(flipped))),flipped)
            self.assertEqual(set(states),set(range(machine.states)))

    def test_controls(self):
        self.assertEqual(memory.Ordered(1000).states,1998)
        self.assertEqual(memory.Shuffled(memory.Counter(1000)).states,1<<999)
        with self.assertRaises(ValueError):
            memory.Ordered(1)
        with self.assertRaises(ValueError):
            memory.Ordered(3).read([0]*15)
        with self.assertRaises(ValueError):
            memory.Shuffled(memory.Counter(3)).read([1,0,2])

    def test_overlapping_stages(self):
        rng = Random(797)
        for high in range(2,10):
            for width in range(high,2*high-1):
                length,limit = memory.times(high,width)
                self.assertLessEqual(length,limit)
                machine = list(memory.transitions(high,width))
                self.assertEqual(len(machine),limit)
                for d in range(1,high+1):
                    for _ in range(4):
                        word = rng.choices((0,1),k=obs.period(d)-1)
                        word.append(1-sum(word)%2)
                        stream = cycle(word)
                        state = 0
                        for step in machine:
                            state = step(state,next(stream))
                            self.assertTrue(0<=state<width)
                        self.assertEqual(high-state,d)
        for d in (1,2,3):
            for v in product(range(2),repeat=obs.period(d)):
                if sum(v)%2:
                    self.assertEqual(memory.extended(3,3,cycle(v)),d)
        self.assertEqual(memory.times(3,3),(23,23))
        self.assertEqual(memory.times(4,4),(39,39))
        self.assertEqual(memory.times(5,5),(86,86))
        self.assertEqual(memory.times(6,7),(143,143))
        self.assertEqual(memory.times(7,7),(287,294))
        with self.assertRaises(ValueError):
            memory.times(7,6)

    def test_one_missing_state(self):
        for h in range(3,101):
            w = 2*h-3
            want = (2<<h)+(7 if h<7 else 6)
            self.assertEqual(memory.times(h,w),(want,want))
        # All paths of depth H=7, grouped by the first six bits,
        # current internal state and running parity. The suffix repeats.
        steps = list(memory.transitions(7,11))
        self.assertEqual(len(steps),262)
        for prefix in product((0,1),repeat=6):
            state = 0
            for f,b in zip(steps,prefix):
                state = f(state,b)
            live = {(state,sum(prefix)%2)}
            for f in steps[6:256]:
                live = {(f(s,b),p^b) for s,p in live for b in (0,1)}
                self.assertTrue(all(0<=s<11 for s,_ in live))
            for s,p in live:
                if p:
                    for f,b in zip(steps[256:],prefix):
                        s = f(s,b)
                    self.assertEqual(s,0)
        for d in (1,2):
            for v in product((0,1),repeat=obs.period(d)):
                if sum(v)%2:
                    self.assertEqual(memory.extended(7,11,cycle(v)),d)

    def test_large_overlap(self):
        # Collapse an arbitrarily long first span by using the exact
        # parity of whole smaller periods. Check the last two symbols
        # of that span and the entire suffix by the real transitions.
        rng = Random(798)
        for h,g in ((12,3),(13,4),(14,5)):
            r = h-g
            w = 2*r+1
            self.assertEqual(memory.times(h,w),((2<<h)+(2<<g)-2,)*2)
            rules = list(memory.transitions(h,w))
            tail = rules[-(2<<g):]
            for d in range(1,g+1):
                p = obs.period(d)
                words = product((0,1),repeat=p) if g<=3 else (
                    rng.choices((0,1),k=p) for _ in range(1024))
                for v in words:
                    if sum(v)%2==0:
                        continue
                    saved = v[((1<<g)-1)%p]
                    state = 2*(r-1)+(saved^v[-2]^v[-1])
                    for f,b in zip(tail,cycle(v[-2:]+v[:-2])):
                        state = f(state,b)
                    self.assertEqual(h-state,d)
            for d in range(1,h+1):
                v = rng.choices((0,1),k=obs.period(d)-1)
                v.append(1-sum(v)%2)
                state = 0
                for f,b in zip(rules,cycle(v)):
                    state = f(state,b)
                    self.assertTrue(0<=state<w)
                self.assertEqual(h-state,d)


if __name__=="__main__":
    unittest.main()
