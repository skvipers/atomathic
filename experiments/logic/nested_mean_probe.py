"""R853. Reproducible importance sampling of crossings, and block residues."""
from argparse import ArgumentParser
from collections import Counter
import csv
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import subprocess
import sys

from experiments.paths import TRIALS
from .nested_mean_residues import distance, half_sum, paired, probabilities
from .nested_mean_windows import bits

DEPTHS = (20, 21, 64, 65, 256, 257, 1024, 1025, 4096, 4097, 16384, 16385)
HEADER = ("depth", "samples", "seed", "kind", "value", "weight")
SAMPLES = TRIALS / "nested_mean_probe.csv"


def design():
    for d in DEPTHS:
        yield d, 200000 if d < 1000 else 100000 if d < 10000 else 50000, 853000000+d


def generate(exe):
    print(",".join(HEADER))
    for d, n, seed in design():
        args = [str(Path(exe).resolve()), str(d), str(n), str(seed), "--probe"]
        print(subprocess.check_output(args, text=True).strip(), flush=True)


@dataclass(frozen=True)
class Probe:
    depth: int
    count: int
    hist: Counter
    residues: tuple

    def moment(self, power):
        return Fraction(sum(k**power*v for k, v in self.hist.items()), self.hist.total())

    def law(self, modulus):
        if modulus < 1 or 24 % modulus:
            raise ValueError("A divisor of 24 is required")
        return probabilities([sum(self.residues[i::modulus]) for i in range(modulus)])


def report(path=SAMPLES):
    plan = set(design())
    data = {d: {"internal": Counter(), "residue": Counter()} for d in DEPTHS}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        if tuple(next(reader)) != HEADER:
            raise ValueError("Unexpected columns")
        for d, n, seed, kind, value, weight in reader:
            d, n, seed, value, weight = map(int, (d, n, seed, value, weight))
            if (d, n, seed) not in plan or kind not in data[d] or weight < 0:
                raise ValueError("Unexpected trial")
            table = data[d][kind]
            if value in table:
                raise ValueError("Repeated bin")
            table[value] = weight
    out = []
    for d, n, _ in design():
        hist, r = data[d]["internal"], data[d]["residue"]
        if set(r) != set(range(24)) or not 0 < r.total() <= n << bits(d):
            raise ValueError("Incomplete residue counts")
        if not 0 < hist.total() <= n*d or min(hist) < 1 or max(hist) > d+1:
            raise ValueError("Invalid intersection data")
        out.append(Probe(d, n, hist, tuple(r[i] for i in range(24))))
    return out


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--generate", metavar="EXE")
    parser.add_argument("--csv", default=SAMPLES)
    args = parser.parse_args()
    if args.generate:
        generate(args.generate)
        sys.exit()
    rows = report(args.csv)
    print("depth trials E(H) E(H^3)^(1/3) max observed / odd(D) odd(D+1) TV(8) TV(3)")
    for r, s in zip(rows[::2], rows[1::2]):
        def tv(m):
            return float(distance(half_sum(r.law(m), s.law(m)), paired(m)))
        print(r.depth, r.count, f"{float(r.moment(1)):.5f} {float(r.moment(3))**(1/3):.5f}",
              max(r.hist), f"{float(r.law(2)[1]):.6f} {float(s.law(2)[1]):.6f}",
              f"{tv(8):.6f} {tv(3):.6f}")
