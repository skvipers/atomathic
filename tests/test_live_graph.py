"""Streaming schedules. A return to a vertex need not force another lap."""
from fractions import Fraction
import unittest

from experiments.signals import live_graph as graph


def path(g, word, start=0):
    vertices = [start]
    for c in word:
        nxt, = (j for j, b in g[vertices[-1]] if str(b) == c)
        vertices.append(nxt)
    return vertices


class LiveGraphTest(unittest.TestCase):
    def test_deadlines_and_cost(self):
        for d, feedback in ((8, True), (10, False)):
            self.assertFalse(graph.prune(graph.build(d-1, feedback)))
            self.assertEqual(graph.verify(d, feedback)[2], Fraction(4, 3))

    def test_feedback_language(self):
        g = graph.prune(graph.build(8, True))
        loops = ('001100111111001111', '011111001111')
        self.assertEqual(set(graph.readings(g)), {('01', w) for w in loops})
        self.assertEqual([v for v in g if len(g[v]) > 1], [path(g, '010')[-1]])
        start = path(g, '01')[-1]
        for word in loops:
            self.assertEqual(path(g, word, start)[-1], start)

    def test_fixed_language(self):
        g = graph.prune(graph.build(10, False))
        direct = {('00100111', '010111'), ('001110001', '101110')}
        repeat = '110101'
        laps = set(graph.readings(g))
        exits = {(a, b) for a, b in laps if a.startswith('11011')}
        self.assertEqual(len(exits), 6)
        self.assertEqual(laps, direct | exits | {(repeat + a, b) for a, b in exits}
                         | {('11010111', '010111')})
        # The first-return enumeration stops before taking a delayed exit.
        # Exactly one cycle vertex has two continuations. Its extra loop
        # adds a copy of 110101 to the beginning of each of the six exits.
        fork = path(g, repeat + '1101')[-1]
        cycles = set()
        for prefix, cycle in laps:
            start = path(g, prefix)[-1]
            loop = path(g, cycle, start)
            self.assertEqual(loop[-1], start)
            cycles.update(loop)
        self.assertEqual([v for v in cycles if len(g[v]) > 1], [fork])
        self.assertEqual(path(g, '011101', fork)[-1], fork)
        for prefix, cycle in exits:
            self.assertEqual(path(g, repeat*7 + prefix)[-1],
                             path(g, repeat + prefix)[-1])
            self.assertIn(cycle, '010111'*2)
