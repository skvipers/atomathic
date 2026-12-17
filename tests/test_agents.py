import unittest
from copy import deepcopy
from fractions import Fraction
from itertools import product

from experiments.workspace.agents import (Agent, HOLDOUT, MODES, bound, episode,
                                          joint_gain, replay, safety, train, validate)
from experiments.workspace.routing import SEPARATE, run
from experiments.workspace.streams import (cycle_wait, cycles, displacement,
                                           distribution, durations)


class AgentTests(unittest.TestCase):
    def test_safety_and_bound(self):
        self.assertEqual(safety("fixed"), (322, 78, 0, 0))
        for cost, faster in enumerate((17, 10, 3, 0)):
            self.assertEqual(safety("paired", cost), (322, 75 + cost, faster, 0))
        self.assertEqual(bound(), ((57, 63, 63, 69, 63, 63, 75), 1, 75))
        self.assertEqual(safety("paired", delays=range(25, 31)), (133, 80, 42, 0))

    def test_times_from_closed_form(self):
        for c in (0, 1, 2, 7, 40):
            for d in (22 + c, 23 + c, 40 + c, 100 + c):
                times = [run(SEPARATE, "paired", c, r, 1, delay=d)[0]
                         for r in (None, 0, 3, 1, 4, 2, 5)]
                self.assertEqual(times, [d + 24, *([max(d + 24, 64 + c)] * 2),
                                         *(max(d + 6 * k + 26, 64 + c) for k in range(1, 5))])

    def test_observations_and_freeze(self):
        agent = Agent(5)
        for i in range(20):
            agent.observe((0, 0), 0, i)
        self.assertEqual(list(agent.memory[0, 0][0]), list(range(4, 20)))
        self.assertEqual(agent.decide((1, 1), False), 0)
        agent.observe((0, 0), 1, 9)
        self.assertEqual(agent.decide((0, 0), False), 1)
        for mode, minutes in zip(MODES, (56.108844, 56.483844, 55.867347)):
            team = train(0, mode)
            before = deepcopy(team)
            self.assertAlmostEqual(validate(team, HOLDOUT).minutes, minutes, places=6)
            for original, frozen in zip(before, team):
                self.assertEqual(original.memory, frozen.memory)
                self.assertEqual(original.rng.getstate(), frozen.rng.getstate())

    def test_two_joint_changes(self):
        actions = []
        args = 23, 0, 1
        self.assertEqual(episode(train(0, "impact"), (0, 2, 1), *args, log=actions).end, 64)
        self.assertEqual(actions, [0, 0, 0, 0, 1, 0])
        self.assertEqual([replay(actions, i, *args) for i in range(6)], [64, 64, 64, 70, 65, 70])
        self.assertEqual(joint_gain(*args, tuple(actions), 64), 8)
        actions[4] = 0
        self.assertEqual(replay(actions, 0, *args), 56)


class StreamTests(unittest.TestCase):
    def test_independent_paths_and_limits(self):
        self.assertEqual(durations("fixed"), (44, 60))
        self.assertEqual(durations("paired"), (44, 48))
        self.assertEqual([displacement(p) for p in (0, Fraction(1, 2), 1)], [0, 96, 2304])
        for p in map(Fraction, ("0", "1/4", "1/2", "3/4", "9/10", "1")):
            self.assertEqual(distribution(p, "paired"), {0: 1})
            self.assertEqual(sum(distribution(p).values()), 1)
            # Directly enumerate prefixes, with no hidden initial state.
            law = {}
            for bits in product(range(2), repeat=8):
                copies = sum(x == y for x, y in zip(bits, bits[4:]))
                prob = p**copies * (1 - p)**(4 - copies) / 16
                wait = 8 * max(2 * sum(bits[i:]) - len(bits[i:]) for i in range(9))
                if prob:
                    law[wait] = law.get(wait, 0) + prob
            self.assertEqual(distribution(p, length=8), law)

    def test_reversal(self):
        values = {w: cycle_wait(w) for w in cycles()}
        self.assertEqual((len(values), min(values.values()), max(values.values())), (16, 12, 23))
        w = "0000111101001011"
        self.assertEqual((values[w], cycle_wait(w[::-1])), (20, 12))
        self.assertEqual(max(v - cycle_wait(s[::-1]) for s, v in values.items()), 8)
