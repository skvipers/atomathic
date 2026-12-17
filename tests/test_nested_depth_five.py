from itertools import combinations_with_replacement, product
import unittest

from experiments.logic import nested_depth_five as five, nested_depth_memory as memory
from experiments.logic import nested_observer as obs


class DepthFiveTests(unittest.TestCase):
    def replay(self,d,first):
        size = obs.period(d)
        word = first[:size]
        self.assertEqual(len(first),64)
        self.assertEqual(first,word*(64//size))
        tree = obs.from_word(word)
        self.assertEqual(bytes(obs.observe(tree,85)),first+first[:21])
        self.assertEqual(memory.extended(5,5,first+first[:22]),d)

    def test_witnesses(self):
        for b,c in product(range(2),repeat=2):
            expected = bytes((c,b,1^b^c,0,c,b,1^b^c))
            for d,word in enumerate(five.templates(b,c),1):
                self.assertEqual(word[14:]+word[:5],expected)
                self.assertEqual(word[13:],bytes((d-1,c,b)))
                alt = word[:14]+bytes((1-c,b))
                for label,start in ((d,word),(3,alt)):
                    pattern = start+start[:5]
                    self.replay(label,start*4)
                    # All 3-bit suffixes of depth four and all completions
                    # with the opposite parity at depths one through four.
                    originals = [start*4]
                    for end in product(range(2),repeat=3):
                        fix = 1^(sum(pattern+bytes(end))%2)
                        other = (pattern+bytes((fix,))+bytes(7)+bytes(end))*2
                        self.replay(4,other)
                        originals.append(other)
                    for original in originals:
                        for bits in product(range(2),repeat=3):
                            if (sum(bits)^sum(original[-3:]))&1:
                                self.replay(5,original[:-3]+bytes(bits))

    def test_hit_layers(self):
        clauses = (((1,2),),((0,3),(3,0)),((2,2),(3,0)))
        direct = {layer for layer in combinations_with_replacement(five.EDGES,5)
                  if all(any(edge in layer for edge in clause) for clause in clauses)}
        self.assertEqual(five._layers_hitting(clauses),direct)
        five._layers_hitting.cache_clear()

    def test_search(self):
        self.assertEqual(five.search(),(1270,162,16,124,0))
        self.assertEqual(len(list(memory.transitions(5,5))),86)


if __name__=="__main__":
    unittest.main()
