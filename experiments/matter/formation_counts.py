"""R331. Exact joint counts, with denominators including unsuccessful starts."""
import argparse
import csv
from math import comb
from pathlib import Path
import subprocess

from experiments.paths import DATA_DIR
from experiments.matter.formation import classify

TABLE = DATA_DIR / 'formation_counts.csv'
DEPTH = {'all': 16, 'sparse': 22}
HEADER = 'mode,pairs,weight,edges,one,two,counter'.split(',')+[
    f'counter_d{i}' for i in range(1, 6)]
ZERO = (0,)*8


def population(mode, n, k, edges=None):
    """edges=True requires both end pairs nonempty, False is its complement."""
    if mode not in DEPTH or n < 0:
        raise ValueError('Unknown ensemble or negative size')

    def base(pairs):
        slots = 2*pairs if mode == 'all' else 2*pairs-k+1
        return comb(slots, k) if 0 <= k <= slots else 0

    total = base(n)
    if edges is None:
        return total
    both = base(n)-2*base(n-1)+base(n-2) if n >= 2 else total*int(k > 0)
    return both if edges else total-both


def result(seed):
    d = classify(seed)
    m = d['molecules']
    if d['units'] or d['escaped'] or len(m) not in (1, 2):
        return ZERO
    if len(m) == 1:
        return (1, 0)+(0,)*6
    (a, p), (b, q) = m
    return (0, 1)+tuple(int(b == a+4 and p == q == (4-t) % 6) for t in range(6))


def check(counts):
    for (mode, n, k, edges), (one, two, *cases) in counts.items():
        total = population(mode, n, k, edges)
        if not (1 <= n <= DEPTH[mode] and edges in (0, 1)
                and len(cases) == 6 and min(cases) >= 0 and sum(cases) <= two
                and one >= 0 and 0 < one+two <= total):
            raise ValueError((mode, n, k, edges, one, two, cases, total))
    for mode, depth in DEPTH.items():
        for n in range(1, depth+1):
            # Two units give precisely one clean M iff they approach.
            expected = n*(n+(1 if mode == 'all' else -1))//2
            if totals(counts, mode, n, 2)[1:] != (expected, 0, 0):
                raise ValueError((mode, n, 'Incorrect two-unit counts'))
    return counts


def read(path=TABLE):
    with path.open(encoding='ascii', newline='') as f:
        rows = csv.reader(f)
        if next(rows) != HEADER:
            raise ValueError('Unknown table header')
        return check(unpack((r[0], r[1:]) for r in rows))


def unpack(rows):
    counts = {}
    for mode, row in rows:
        n, k, edge, *values = map(int, row)
        key = mode, n, k, edge
        if key in counts:
            raise ValueError('Duplicate row')
        counts[key] = tuple(values)
    return counts


def generate(scan):
    counts = check(unpack((mode, line.split()) for mode, depth in DEPTH.items()
                          for line in scan(mode, depth).splitlines()))
    with TABLE.open('w', encoding='ascii', newline='') as f:
        rows = csv.writer(f, lineterminator='\n')
        rows.writerow(HEADER)
        for key in sorted(counts):
            rows.writerow((*key, *counts[key]))
    return counts


def totals(counts, mode, n, k=None, edges=None, delay=0):
    if not 1 <= n <= DEPTH[mode]:
        raise ValueError('Size outside the exact census')
    keys = [(mode, n, weight, edge)
            for weight in (range(2*n+1) if k is None else [k])
            for edge in ([0, 1] if edges is None else [int(edges)])]
    fields = range(8) if delay is None else (0, 1, 2+delay)
    return (sum(population(*key) for key in keys),
            *(sum(counts.get(key, ZERO)[i] for key in keys) for i in fields))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--rebuild', type=Path, help='path to the compiled formation_scan')
    scan = cli.parse_args().rebuild
    if scan:
        data = generate(lambda mode, n: subprocess.check_output(
            [str(scan.resolve()), str(n), mode], text=True))
    else:
        data = read()
    for mode, depth in DEPTH.items():
        for n in range(1, depth+1):
            print(mode, 2*n, *totals(data, mode, n))
