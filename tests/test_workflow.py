import unittest

from experiments.observers.workflow import (
    BLOCK, POLICIES, Scenario, report, simulate, workload,
)


class WorkflowTests(unittest.TestCase):
    def test_same_observations_opposite_ranking(self):
        for seed in (None, 42):
            a, b = Scenario(), Scenario(preventable=False)
            self.assertEqual(simulate("none", a, 3, seed), simulate("none", b, 3, seed))
            self.assertLess(max(workload("flagged", a)), max(workload("none", a)))
            self.assertGreater(max(workload("flagged", b)), max(workload("none", b)))

    def test_accounting(self):
        for model in (Scenario(), Scenario(preventable=False), Scenario(draft=4)):
            for rule in POLICIES:
                events = simulate(rule, model, 3, 17)
                for role, load in zip(("author", "reviewer"), workload(rule, model)):
                    queue = [e for e in events if e.role == role]
                    self.assertEqual(sum(e.end - e.start for e in queue), 3 * load)
                    self.assertTrue(all(x.end <= y.start for x, y in zip(queue, queue[1:])))
                for job in range(3 * len(BLOCK)):
                    path = [e for e in events if e.job == job]
                    self.assertEqual(path[0].ready, job * model.gap)
                    self.assertTrue(all(e.start >= e.ready for e in path))
                    self.assertTrue(all(x.end == y.ready for x, y in zip(path, path[1:])))
                    self.assertEqual(sum(e.stage == "review" for e in path), 1)
                    self.assertIn(path[-1].stage, ("review", "recheck"))

    def test_load_and_delays(self):
        self.assertEqual(workload("none", Scenario()), (208, 224))
        self.assertEqual(workload("flagged", Scenario()), (182, 216))
        self.assertEqual(workload("flagged", Scenario(draft=4)), (102, 216))
        self.assertEqual(workload("flagged", Scenario(clarify=4)), (192, 226))
        for rule, unfinished, returns, tail in [
            ("none", 22, 200, 333), ("flagged", 2, 50, 40), ("all", 92, 0, 1041)
        ]:
            result = report(rule, Scenario())
            self.assertEqual((result["unfinished"], result["returns"], result["p95"]),
                             (unfinished, returns, tail))

    def test_random_orders(self):
        for seed in range(5):
            for preventable, winner in [(True, "flagged"), (False, "none")]:
                times = {rule: report(rule, Scenario(preventable=preventable), seed=seed)["p95"]
                         for rule in POLICIES}
                self.assertEqual(min(times, key=times.get), winner)
