from collections import Counter
import csv
from math import exp
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from experiments.logic import nested_mean as mean
from experiments.logic import nested_mean_bounds as bounds
from experiments.logic import nested_mean_check as check
from experiments.logic import nested_mean_density as density
from experiments.logic import nested_mean_probe as probe
from experiments.logic import nested_mean_residues as residues
from experiments.logic import nested_mean_windows as windows
from experiments.logic import nested_threshold as threshold


class WindowTests(unittest.TestCase):
    def test_bounds_and_pruning(self):
        rows = bounds.bounds(40, table=True)
        other = bounds.bounds(40, table=True, prune=False)
        self.assertEqual(len(rows), 38)
        self.assertEqual(rows[-1], bounds.Bounds(40, 2013612345760, 6444919308615, 39128))
        self.assertEqual(other[-1].upper, 6788720666736)
        self.assertEqual(next(a.depth for a, b in zip(rows, other)
                              if a.upper < b.upper), 9)
        for a, b in zip(rows, other):
            self.assertLessEqual(a.upper, b.upper)
            self.assertLessEqual(b.upper, mean.total(a.depth))
            if a.depth <= 21:
                exact = mean.summary(a.depth)[1].cost
                self.assertLessEqual(a.own, exact)
                self.assertLessEqual(exact, a.upper)
        for row in rows[:10]:
            w = check.profile(row.depth)
            w.append(0)
            own = sum(len({v for v in w[i:i+3] if v > min(w[i], w[i+2])})
                      for i in range(0, len(w)-1, 2)) - 1
            self.assertEqual(row.own, own)

    def test_windows_and_potential(self):
        self.assertLess(16*(4*len(windows.SHIFTS)+7+len(windows.CUTOFFS))*
                        exp(-windows.PENALTY), .005)
        for layer in density.layers(15):
            self.assertLessEqual(layer.states/(1 << layer.depth),
                                 windows.potential_tail(layer.depth))
        results = windows.report()
        self.assertEqual([r.depth for r in results], list(windows.DEPTHS))
        self.assertEqual(sum(r.count for r in results), 4488000)
        for r in results:
            self.assertLessEqual(r.lo, r.estimate)
            self.assertLessEqual(r.estimate, r.hi)
            self.assertGreaterEqual(r.potential_max, 10/9)
            if r.depth <= 21:
                exact = mean.summary(r.depth)[1].average
                self.assertLessEqual(r.lo, exact)
                self.assertLessEqual(exact, r.hi)
        self.assertAlmostEqual(results[-2].estimate, 3559.93798, places=4)
        self.assertAlmostEqual(results[-1].estimate, 3536.88448, places=4)
        self.assertLess(results[-4].potential_max, 1.283)
        with self.assertRaises(ValueError):
            windows.upper(Counter({0: 1}), 10, 10)
        with self.assertRaises(ValueError):
            windows.estimate(6, {k: Counter({0: 2}) for k in windows.KINDS})

    def test_probe_trial(self):
        rows = probe.report()
        self.assertEqual([r.depth for r in rows], list(probe.DEPTHS))
        self.assertEqual(sum(r.count for r in rows), 1700000)
        self.assertAlmostEqual(float(rows[0].moment(1)), 3.01970, places=4)
        pair = residues.half_sum(rows[-2].law(8), rows[-1].law(8))
        self.assertAlmostEqual(float(residues.distance(pair, residues.paired(8))), .001618,
                               places=5)
        with self.assertRaises(ValueError):
            rows[0].law(5)
        with self.assertRaises(ValueError):
            bounds.at_crossing(2)

    @unittest.skipUnless(shutil.which("g++"), "requires G++")
    def test_native_all_edges_all_windows_and_crossings(self):
        Path("build").mkdir(exist_ok=True)
        with TemporaryDirectory(dir="build") as directory:
            exe = str(Path(directory).resolve() / "windows.exe")
            subprocess.run(["g++", "-std=c++17", "-O2", "native/nested_mean_windows.cpp",
                            "-o", exe], check=True)
            for d in range(3, 16):
                w = check.profile(d)
                support = set(w)-{0}
                prices = threshold.fixed_costs(w)
                w.append(0)
                cumulative = [0]
                for i in range(2 << d):
                    cumulative.append(cumulative[-1]+(i in support))
                total = tests = 0
                text = subprocess.check_output([exe, str(d), "--check"], text=True)
                for line in text.splitlines():
                    kind, *data = line.split()
                    h, j, count = map(int, data)
                    if kind == "edge":
                        # Internal horizontal words use the low bit first.
                        j = int(f"{j:0{max(1,h-1)}b}"[::-1], 2)
                        i = 0 if not h else (1 << h)+2*j if h < d else (2 << d)-2*j-2
                        lo, hi = sorted((w[i], w[i+2]))
                        expected = cumulative[hi+1]-cumulative[lo+1]
                        total += count
                    else:
                        self.assertEqual(kind, "block")
                        expected = cumulative[(j+1) << h]-cumulative[j << h]
                    self.assertEqual(count, expected)
                    tests += 1
                self.assertEqual(tests, 3*(1 << d)-2)
                self.assertEqual(total, sum(prices[t] for t in support)+1)
                text = subprocess.check_output([exe, str(d), "--probe-check"], text=True)
                samples = {"residue": Counter(), "internal": Counter()}
                for _, _, _, kind, key, value in csv.reader(text.splitlines()):
                    samples[kind][int(key)] = int(value)
                self.assertEqual(tuple(samples["residue"][i] for i in range(24)),
                                 residues.exact(d, 24))
                h = samples["internal"]
                observed = probe.Probe(d, 0, h, ())
                exact = bounds.at_crossing(d)
                self.assertEqual(2*h.total(), exact.count)
                self.assertEqual(observed.moment(1), exact.first)
                self.assertEqual(observed.moment(3), exact.third)
                self.assertEqual(max(h), exact.peak)
            for script, extra in ((windows, []), (probe, ["--probe"])):
                d, n, seed = next(script.design())
                expected = [line for line in script.SAMPLES.read_text(encoding="ascii").splitlines()
                            if line.startswith(f"{d},{n},{seed},")]
                observed = subprocess.check_output([exe, str(d), str(n), str(seed), *extra],
                                                   text=True).splitlines()
                self.assertEqual(observed, expected)
