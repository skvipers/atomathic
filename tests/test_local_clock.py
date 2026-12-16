import unittest

from experiments.observers import causal
from experiments.observers import local_clock as clock


class ClockTests(unittest.TestCase):
    def test_only_local_history(self):
        obs = clock.Observer(3)
        for channel in [2, 0, 0, 0, 0]:
            obs.hear(channel)
        self.assertIsNone(obs.clock)
        obs.hear(1)
        self.assertEqual((obs.clock, obs.probe), (0, 1))
        for channel in [0, 0, 1, 0, 2, 0, 1, 1]:
            obs.hear(channel)
        self.assertEqual(obs.readings, [2, 0])

    def test_no_repetition_in_first_pulse_channel(self):
        for order in causal.ORDERS:
            arrivals = causal.run(81,42,order)["arrivals"]
            self.assertEqual(sorted(arrivals), list(range(81)))

    def test_loops_and_corner_law(self):
        for level,n in enumerate(causal.SIZES, 3):
            net = causal.run(n, 17, "random")
            ports = net["portOrder"]
            self.assertEqual(ports, causal.run(n, 1, "stack")["portOrder"])
            for v,near in enumerate(ports):
                loops = [clock.orbit(ports,(v,u)) for u in near]
                for path in loops:
                    self.assertEqual(path[0], path[-1])
                    self.assertEqual(len(set(path)),len(path)-1)
                lengths = sorted(len(path)-1 for path in loops)
                self.assertEqual(lengths[0],3)
                if len(near)==2:
                    self.assertEqual(lengths[1],3*(2**level-1))
                    run = clock.measure(ports,v,12,"queue",8)
                    self.assertEqual(run["readings"],[max(net["best"])]*8)

    def test_replay_with_counters_only(self):
        for mode in clock.MODES:
            for node in [0,1,5,17]:
                run = clock.experiment(81,node,7,mode,8)
                self.assertEqual(run,clock.experiment(81,node,7,mode,8))
                lengths = [len(p)-1 for p in run["paths"]]
                hops = [0]*len(lengths)
                obs = clock.Observer(len(hops))
                for k,channel in enumerate(run["trace"],1):
                    hops[channel] += 1
                    if hops[channel] % lengths[channel] == 0:
                        obs.hear(channel)
                    self.assertEqual(obs.clock is not None, k>=run["learned"])
                    self.assertEqual(obs.pending is not None, k>=run["started"])
                self.assertEqual(obs.counts, run["counts"])
                self.assertEqual(obs.readings, run["readings"][:1])
                self.assertEqual(len(run["readings"]), 8)

    def test_priorities_begin_after_learning(self):
        runs = [clock.experiment(mode=m) for m in ("random","slow","fast")]
        for r in runs:
            self.assertEqual(r["trace"][:r["learned"]],runs[0]["trace"][:runs[0]["learned"]])
            self.assertEqual(r["paths"],runs[0]["paths"])
        regular,slow,fast = [sum(r["readings"]) for r in runs]
        self.assertLess(slow,regular)
        self.assertLess(regular,fast)

    def test_local_clock_can_misidentify_shortest(self):
        early = clock.experiment(27,5,7,threshold=4)
        late = clock.experiment(27,5,7,threshold=16)
        self.assertEqual(early["counts"],[4,3,1])
        self.assertEqual(late["counts"],[8,16,4])
        self.assertEqual([len(r["paths"][r["clock"]])-1 for r in (early,late)],[6,3])
        self.assertEqual(early["trace"][:early["learned"]],late["trace"][:early["learned"]])

    def test_parameters(self):
        for args in (dict(size=9),dict(node=-1),dict(node=27,size=27),dict(seed=-1),
                     dict(threshold=0),dict(samples=129),dict(samples=True),dict(node=False),dict(mode="stack")):
            with self.assertRaises(ValueError):
                clock.experiment(**args)


if __name__ == "__main__":
    unittest.main()
