from itertools import product
from random import Random
import unittest

from experiments.logic import nested_depth_stages as stages
from experiments.logic import nested_observer as obs


class StageTests(unittest.TestCase):
    def test_exact_schedule_and_width(self):
        for g, used, budget, groups in (
            (38, 4, 15, ((11, 2), (11, 1))),
            (37, 8, 11, ((8, 3), (8, 2), (9, 2))),
            (36, 14, 9, ((5, 4), (3, 3), (6, 3), (7, 2), (5, 1))),
        ):
            plan = stages.find(40, g)
            self.assertEqual((plan.used, plan.width), (used, 1 << budget))
            self.assertEqual(tuple((x.b, len(x.moduli)) for x in plan.groups), groups)
            self.assertIsNone(stages.search(40, g, budget-1))
            for group in plan.groups:
                self.assertLess(group.error(), 1)
                self.assertLessEqual(2*(max(group.moduli)+39), plan.width)
            self.assertEqual(len(list(plan.schedule())), plan.blocks-1)

    def test_repeated_blocks_and_all_large_depths(self):
        random = Random(823)
        for g in (36, 37, 38):
            plan = stages.find(40, g)
            for d in range(1, 41):
                for _ in range(60):
                    if d <= g:
                        word = [random.randrange(1, 2<<d, 2) << (g-d)]
                    else:
                        word = random.choices(range((2<<g)+1), k=(1 << (d-g))-1)
                        word.append(1 - sum(word)%2)
                    data = word * (plan.blocks // len(word))
                    self.assertEqual(plan.recover(data), d)
                    if d < 40:
                        data[-1] += 1
                        self.assertEqual(plan.recover(data), 40)

    def test_small_trees_and_exhaustive_weights(self):
        for h in range(2, 8):
            for d in range(1, min(h, 3)+1):
                for prefix in product((0,1), repeat=min(5, obs.period(d)-1)):
                    word = prefix + (1-sum(prefix)%2,) + (0,)*(obs.period(d)-len(prefix)-1)
                    raw = tuple(obs.observe(obs.from_word(word), obs.period(h)))
                    for g in range(2, h+1):
                        seq = [sum(raw[i:i+(2<<g)]) for i in range(0, len(raw), 2<<g)]
                        self.assertEqual(stages.find(h, g).recover(seq), d)
        for h, g in ((13, 11), (14, 11), (15, 11), (16, 13)):
            plan = stages.find(h, g)
            for x in range(1, 2<<g):
                if x != 1<<g:
                    self.assertEqual(plan.recover([x]*plan.blocks), g-stages.order(x))

    def test_checks(self):
        with self.assertRaises(ValueError):
            stages.Plan(40, 38, 15, ())
        plan = stages.find(40, 36)
        for bad in ([1], [True]*16, [-1]*16, [1<<38]*16):
            with self.assertRaises(ValueError):
                plan.recover(bad)


if __name__ == "__main__":
    unittest.main()
