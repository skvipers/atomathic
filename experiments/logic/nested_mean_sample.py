"""R837. Estimate the mean over distinct heights with two bounded indicators.

Report the saved experiment by default. --generate needs the compiled sampler
and emits reproducible CSV on stdout. All interval endpoints for raw means are
rational. The probability statement assumes ideal independent uniform draws.
"""
from argparse import ArgumentParser
from collections import defaultdict
import csv
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt, sqrt
from pathlib import Path
import subprocess
import sys

from experiments.paths import TRIALS
from .nested_mean import total

DEPTHS = (6, 7, 20, 21, 64, 65, 256, 257, 1024, 1025, 4096, 4097, 10000, 10001)
HEADER = ("depth", "samples", "seed", "ordinary", "crossing")
SAMPLES = TRIALS / "nested_mean_sample.csv"


def design():
    for d in DEPTHS:
        for i in range(4):
            yield d, 125000 if d < 1000 else 250000, 83700000+10*d+i


def generate(exe):
    """Run each disjoint seeded trial once, without changing the saved CSV."""
    print(",".join(HEADER))
    for d, n, seed in design():
        args = [str(Path(exe).resolve()), str(d), str(n), str(seed)]
        print(subprocess.check_output(args, text=True).strip(), flush=True)


def interval(successes, count):
    """Binomial KL bound. 4*14*exp(-9) < 0.01 over the complete design."""
    if type(count) is not int or type(successes) is not int or not 0 <= successes <= count or not count:
        raise ValueError("Invalid trial counts")
    def ceil_sqrt(x):
        return 1+isqrt(x-1) if x else 0
    return (max(0, successes-ceil_sqrt(18*successes)),
            min(count, successes+9+ceil_sqrt(81+18*successes)))


@dataclass(frozen=True)
class Result:
    depth: int
    count: int
    ordinary: int
    crossing: int
    estimate: Fraction
    lower: Fraction
    upper: Fraction


def estimate(d, count, ordinary, crossing):
    lo, hi = interval(ordinary, count)
    a, b = interval(crossing, count)
    if not lo:
        raise ValueError("Too few ordinary successes for a finite ratio bound")
    num = total(d)+1
    scale = 2 << d
    def ratio(p, q):
        return Fraction(num*q-count, scale*p)
    return Result(d, count, ordinary, crossing, ratio(ordinary, crossing),
                  max(Fraction(), ratio(hi, a)), ratio(lo, b))


def report(path=SAMPLES):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        if tuple(next(rows)) != HEADER:
            raise ValueError("Unexpected columns")
        raw = [tuple(map(int, row)) for row in rows]
    if sorted(row[:3] for row in raw) != list(design()):
        raise ValueError("The fixed experimental design does not match the CSV")
    totals = defaultdict(CounterRow)
    for d,n,_,p,q in raw:
        if not (0 <= p <= n and 0 <= q <= n):
            raise ValueError("A probability is out of range")
        row = totals[d]
        row.samples += n
        row.ordinary += p
        row.crossing += q
    return [estimate(d,r.samples,r.ordinary,r.crossing) for d,r in sorted(totals.items())]


@dataclass
class CounterRow:
    samples: int = 0
    ordinary: int = 0
    crossing: int = 0


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--generate", metavar="EXE")
    parser.add_argument("--csv", default=SAMPLES)
    args = parser.parse_args()
    if args.generate:
        generate(args.generate)
        sys.exit()
    print("depth trials ordinary crossings mean mean/sqrt(D) bounds on mean")
    for r in report(args.csv):
        print(r.depth,r.count,r.ordinary,r.crossing,
              f"{float(r.estimate):.6f} {float(r.estimate)/sqrt(r.depth):.6f}",
              f"{float(r.lower):.6f} {float(r.upper):.6f}")
