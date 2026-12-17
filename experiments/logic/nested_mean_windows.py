"""R844–845. Estimate the number of attained levels in two kinds of windows.

See docs/logic/NESTED_MEAN_WINDOWS.md for the sampling, deterministic tail
allowances and simultaneous coverage under independent ideal random bits.
"""
from argparse import ArgumentParser
from collections import Counter
import csv
from dataclasses import dataclass
from functools import lru_cache
from math import comb, exp, expm1, fsum, log1p, sqrt
from pathlib import Path
import subprocess
import sys

from experiments.paths import TRIALS

DEPTHS = (6, 7, 20, 21, 64, 256, 1024, 4096, 10000, 10001, 40000, 40001,
          100000, 100001, 1000000, 1000001)
HEADER = ("depth", "samples", "seed", "kind", "value", "frequency")
KINDS = ("edge", "block", "states")
SAMPLES = TRIALS / "nested_mean_windows.csv"
PENALTY = 12
SHIFTS = (10, 25, 50, 100, 200, 500, 1000, 2000, 5000)
CUTOFFS = (128, 256, 512, 1024, 2048, 4096, 8192)


def design():
    for d in DEPTHS:
        n = 500000 if d < 1000 else 200000 if d < 40000 else 160000 if d < 1000000 else 24000
        for i in range(8):
            yield d, n//8, 845000000+10*d+i


def generate(exe):
    print(",".join(HEADER))
    for d, n, seed in design():
        args = [str(Path(exe).resolve()), str(d), str(n), str(seed)]
        print(subprocess.check_output(args, text=True).strip(), flush=True)


def bits(d):
    return min(d, 2+((d-1).bit_length()+1)//2)


def load(path):
    plan = set(design())
    counts = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        if tuple(next(rows)) != HEADER:
            raise ValueError("Unexpected columns")
        for d, n, seed, kind, value, count in rows:
            key = int(d), int(n), int(seed)
            item = int(value)
            if key not in plan or kind not in KINDS or item < 0 or int(count) <= 0:
                raise ValueError("Unexpected trial")
            table = counts.setdefault((key, kind), Counter())
            if item in table:
                raise ValueError("Repeated bin")
            table[item] = int(count)
    hist = {d: {kind: Counter() for kind in KINDS} for d in DEPTHS}
    for key in plan:
        d, n, _ = key
        for kind in KINDS:
            data = counts.get((key, kind))
            if data is None or data.total() != n:
                raise ValueError("Incomplete histogram")
            if ((kind == "edge" and max(data) > 2*d) or
                    (kind == "block" and max(data) > 1 << bits(d))):
                raise ValueError("Out-of-range observation")
            hist[d][kind].update(data)
    return hist


def average(hist):
    return sum(k*v for k, v in hist.items()) / hist.total()


def lower(hist, a):
    """E X >= exp(-penalty/n) * geometric_mean(X+a) - a."""
    exponent = (fsum(v*log1p(k/a) for k, v in hist.items())-PENALTY) / hist.total()
    return a*expm1(exponent)


def upper(hist, a, cap):
    """E min(X,cap) <= a - exp(-penalty/n) * geometric_mean(a-min(X,cap))."""
    if not 0 < cap < a:
        raise ValueError("Require 0 < cap < shift")
    exponent = (fsum(v*log1p(-min(k, cap)/a) for k, v in hist.items())-PENALTY) / hist.total()
    return -a*expm1(exponent)


@lru_cache(maxsize=None)
def potential_tail(k):
    """Bound |S_k|/2^k by counting paths that never went below zero."""
    # After the first 48 source blocks, bound the remaining fraction by 1.
    start = min(k, 48)
    total = 2.0**(-start)
    for j in range(1, start+1):
        m = k-j
        alive = sum(comb(m, (m+r)//2) for r in (-1, 0, 1, 2)
                    if abs(r) <= m and not (m+r) % 2)
        total += alive / (1 << k)
    return total


@dataclass(frozen=True)
class Result:
    depth: int
    count: int
    width: int
    hits: float
    occupancy: float
    estimate: float
    lo: float
    hi: float
    potential: float
    potential_max: float


def estimate(d, hist):
    edge, block, states = (hist[key] for key in KINDS)
    width = 1 << bits(d)
    m = d+1-bits(d)
    lo_x, lo_y = (max(0., *(lower(h, a) for a in SHIFTS)) for h in (edge, block))
    if not lo_y:
        raise ValueError("Too few trials to bound the ratio")
    hi_y = min(upper(block, width+a, width) for a in SHIFTS)
    hi_x = min(upper(edge, 2*d+a, 2*d) for a in SHIFTS)
    for u in (3., 3.5, 4., 4.5, 5., 5.5, 6.):
        cap = 2*u*sqrt(d)
        tail = 4*sqrt(d)*exp(-u*u/2)/u
        hi_x = min(hi_x, upper(edge, cap+1, cap)+tail)
    potential_max = 2.
    for k in CUTOFFS:
        if k <= m:
            potential_max = min(potential_max, upper(states, k+2, k+1)+potential_tail(k))
    def ratio(x, y):
        return width*(x/2-2.0**(-d-1))/y
    x, y = average(edge), average(block)
    return Result(d, edge.total(), width, x, y, ratio(x, y), max(0., ratio(lo_x, hi_y)),
                  ratio(hi_x, lo_y), average(states), potential_max)


def report(path=SAMPLES):
    return [estimate(d, hist) for d, hist in load(path).items()]


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--generate", metavar="EXE")
    parser.add_argument("--csv", default=SAMPLES)
    args = parser.parse_args()
    if args.generate:
        generate(args.generate)
        sys.exit()
    print("depth trials width X Y estimate mean/sqrt(D) bounds potential upper")
    for r in report(args.csv):
        print(r.depth, r.count, r.width, f"{r.hits:.5f} {r.occupancy:.5f}",
              f"{r.estimate:.5f} {r.estimate/sqrt(r.depth):.5f} {r.lo:.5f} {r.hi:.5f}",
              f"{r.potential:.6f} {r.potential_max:.6f}")
