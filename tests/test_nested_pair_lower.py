from collections import Counter, defaultdict
from itertools import combinations
from math import isqrt
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from experiments.logic import nested_pair_hits as hits, nested_pair_lower as lower
from experiments.logic import nested_pairs_check as direct


ROOT = Path(__file__).resolve().parents[1]
FIRST = (4,5,6,7,8,13,14,19,31,42,55,64,72,115)


def greedy_packet(rows):
    """Choose all second probes before any second response. Ties prefer leaves."""
    groups = [rows]
    probes = []
    order = (*range(64,128),*range(1,64))
    while any(len(g)>1 for g in groups):
        def score(t):
            count = 0
            for g in groups:
                ones = sum(row>>t&1 for row in g)
                count += ones*(len(g)-ones)
            return count

        t = max(order,key=score)
        if not score(t):
            raise AssertionError("indistinguishable versions")
        probes.append(t)
        refined = []
        for g in groups:
            for bit in (0,1):
                part = [row for row in g if (row>>t&1)==bit]
                if len(part)>1:
                    refined.append(part)
        groups = refined
    return probes


class PairLowerTests(unittest.TestCase):
    def test_integer_minimum(self):
        self.assertEqual(lower.weighted_lower(1),3)
        for depth in range(2,20):
            n = 1<<depth
            # Any larger b already exceeds the incumbent from the first trial.
            cap = isqrt(5*n//2)
            cap += lower.first_floor(depth,cap)
            exact = min(b+lower.first_floor(depth,b) for b in range(1,cap+1))
            self.assertEqual(lower.weighted_lower(depth),max(2*depth+1,exact))
            self.assertGreaterEqual(exact,isqrt(10*n)-4)
        for depth in (20,40,100,1000):
            s = isqrt(10<<depth)
            self.assertIn(lower.weighted_lower(depth),(s-4,s-3))
        self.assertEqual(lower.weighted_lower(6),22)

    def test_controls(self):
        for depth in range(2,9):
            self.assertEqual(lower.geometry(depth),2<<depth)
        self.assertEqual(list(lower.profiles(22)),[(10,8,2,2),(11,7,2,2),(12,6,2,2)])
        self.assertEqual(lower.small_screen(),{10:(265,1060,0),11:(0,0,0),12:(0,0,0)})

    def test_second_predicate(self):
        # Exhaustive comparison to all fixed subsets on a 3-bit table.
        for size in range(1,9):
            for rows in combinations(range(8),size):
                for b in range(4):
                    direct_check = any(
                        len({x&mask for x in rows})==size
                        for mask in range(8) if mask.bit_count()<=b)
                    self.assertEqual(lower.splittable(rows,b),direct_check)
        self.assertFalse(lower.splittable([1,1],2))

    def test_named_packet(self):
        # The positive witness needs no code from the native lower search.
        self.assertEqual(lower.FIRST,FIRST)
        mask = sum(1<<t for t in FIRST)
        groups = defaultdict(list)
        for _,value in direct.cases(direct.traces(6)):
            groups[mask&value].append(value)
        self.assertEqual((len(groups),max(map(len,groups.values()))),(2948,34))
        sizes = Counter()
        for rows in groups.values():
            second = greedy_packet(rows)
            self.assertEqual(lower.second_packet(rows),tuple(second))
            probes = sum(1<<t for t in second)
            self.assertFalse(mask&probes)
            self.assertEqual(len({x&probes for x in rows}),len(rows))
            sizes[len(second)] += 1
        self.assertEqual(max(sizes),12)
        self.assertEqual(sizes[12],11)
        self.assertEqual(sum(map(len,groups.values())),8129)
        with self.assertRaises(ValueError):
            lower.second_packet((0,0))

    @unittest.skipUnless(shutil.which("g++"),"requires G++ with 128-bit integers")
    def test_native(self):
        build = ROOT/"build"
        build.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=build) as temp:
            binary = Path(temp)/"lower.exe"
            subprocess.run(["g++","-std=c++17","-O3",str(ROOT/"native/nested_pair_lower.cpp"),
                            "-o",str(binary)],check=True)

            def run(*args):
                return subprocess.check_output([str(binary),*map(str,args)],text=True).strip()

            self.assertEqual([lower._unpack(int(v,16)) for v in run("--columns").splitlines()],
                             direct.traces(6))
            self.assertEqual(run("--check",12,*FIRST),"feasible")
            self.assertEqual(run("--check",11,*FIRST),"impossible")
            self.assertEqual(run("--check",26,1),"impossible")
            self.assertTrue(run(22).endswith("total upper 265 weighted 0 packed 0 adjacent 0 survivors 0"))
            self.assertIn("profile 13 ",run("--list",25,13,13))
            self.assertEqual(hits.audit(binary,(6,10),13,13),{13:43})
            self.assertIn("weighted 65054 packed 3",run("--basic",25,13,13))
            self.assertEqual(lower.audit(binary,13,13),{13:3})


if __name__=="__main__":
    unittest.main()
