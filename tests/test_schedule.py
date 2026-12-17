from fractions import Fraction
from itertools import product
import unittest

from experiments.workspace.schedule import (
    LINKS, cases, plans, profile, risk_frontier, schedule, search, summary,
)

SHARED = ((0, 1), (0, 1), (1, 2), (1, 2), (2, 0), (2, 0))
MIXED = ((0, 1), (0, 1), (2, 1), (2, 0), (2, 1), (2, 1))
SEPARATE = ((0, 1),) * 3 + ((2, 1),) * 3


def clock(plan, returned=None, late=None, gap=0):
    """Independent minute clock. Each person has a real queue and a countdown."""
    queues = [[], [], []]
    role = [None] * 3
    active = [None] * 3
    remaining = [16 if p == late else 0 for p in range(3)]
    completed = wait = 0
    for t in range(500):
        for i, current in enumerate(active):
            if current is None or remaining[i]:
                continue
            active[i] = None
            j, stage = current
            if stage == (3 if returned == j else 1):
                completed += 1
            else:
                queues[plan[j][(stage + 1) % 2]].append((t, j, stage + 1))
        if completed == 6:
            return t, wait
        for j, (author, _) in enumerate(plan):
            if j * gap == t:
                queues[author].append((t, j, 0))
        for i, q in enumerate(queues):
            if not remaining[i] and q:
                q.sort()
                _, j, stage = q.pop(0)
                active[i] = (j, stage)
                remaining[i] = (8, 6, 12, 6)[stage]
                if role[i] is not None and role[i] != stage % 2:
                    remaining[i] += 8
                role[i] = stage % 2
            wait += len(q)
            if remaining[i]:
                remaining[i] -= 1
    raise AssertionError("unfinished")


class ScheduleTests(unittest.TestCase):
    def test_staff_symmetry(self):
        # Normalize labelled plans without assuming identical job order.
        normalized = {}
        for plan in product(LINKS, repeat=6):
            a, b = plan[0]
            m = (a, b, 3 - a - b)
            key = tuple((m.index(x), m.index(y)) for x, y in plan)
            normalized[key] = normalized.get(key, 0) + 1
        self.assertEqual(normalized, dict.fromkeys(plans(), 6))

    def test_clock(self):
        for plan in (SHARED, MIXED, SEPARATE, *list(plans())[::571]):
            for j, p, gap in product((None, *range(6)), (None, 0, 1, 2), (0, 4)):
                self.assertEqual(schedule(plan, 8, 6, 8, returned=j, late=p, gap=gap),
                                 clock(plan, j, p, gap))

    def test_robust_optima(self):
        peak, rows = search(switch=8)
        self.assertEqual(peak, 36)
        results = list(summary(peak, rows))
        self.assertEqual([(t, bounds, 6 * len(group)) for _, t, bounds, group in results],
                         [(36, (44, 44), 900), (56, (62, 62), 90),
                          (52, (52, 54), 960), (70, (70, 72), 60)])
        for k, plan in [(0, SHARED), (1, MIXED), (3, SEPARATE)]:
            patterns = {tuple(sorted(profile(p))) for p, _, _ in results[k][3]}
            self.assertEqual(patterns, {tuple(sorted(profile(plan)))})
        self.assertEqual(cases(MIXED, 8, 6, 8), (38, 56, 54, 72))
        self.assertEqual(min(schedule(p, 8, 6, 8, reset=True)[0] for p in plans()), 38)

    def test_probability(self):
        front = risk_frontier()
        self.assertEqual({k: 6 * len(v) for k, v in front.items()},
                         {(36, 62): 900, (38, 51): 30})
        self.assertEqual([clock(MIXED, returned=j)[0] for j in range(6)],
                         [44, 56, 50, 50, 50, 56])
        self.assertEqual({clock(SHARED, returned=j)[0] for j in range(6)}, {62})
        p = Fraction(2, 13)
        self.assertEqual({a * (1 - p) + b * p for a, b in front}, {40})

    def test_swap(self):
        swapped = MIXED[:3] + (MIXED[4], MIXED[3], MIXED[5])
        self.assertEqual(profile(MIXED), profile(swapped))
        for plan, worst in [(MIXED, 56), (swapped, 64)]:
            self.assertEqual(clock(plan)[0], 38)
            self.assertEqual(clock(plan, returned=1)[0], worst)
            self.assertEqual(cases(plan, 8, 6, 8)[1], worst)

    def test_invalid_assignments(self):
        with self.assertRaises(ValueError):
            schedule(((1, 1),) * 6, 8, 6, 8)
        with self.assertRaises(ValueError):
            schedule(SHARED, 8, 6, 8, late=4)
