"""Cross-check the port graph, local transition cache and arithmetic for R171–175."""
from collections import Counter
from itertools import product
import json

from experiments.logic import fibonacci as f
from experiments.logic import fib_sensor


def one_addition(bits, a, b):
    state = a, b, 0, 0
    rows = [state]
    for _ in range(2*bits):
        state = f.step(bits, state)
        rows.append(state)
    if state != (b, (a+b) % (1 << bits), 0, 0):
        raise ValueError(('sum', bits, a, b, state))
    return rows


def direct(bits, full=False):
    """Test every start for small widths, and a complete orbit at each width."""
    machine = f.Circuit(bits)
    count = 0
    if full:
        for a, b in product(range(1 << bits), repeat=2):
            q = start = f.encode(machine.edges, a, b)
            for row in one_addition(bits, a, b)[1:]:
                q = machine.advance(q)
                if q != f.encode(machine.edges, *row):
                    raise ValueError(('cache', bits, a, b, row))
            if machine.advance(q, 2*bits, reverse=True) != start:
                raise ValueError(('inverse', bits, a, b))
            count += 1
    q = start = f.encode(machine.edges, 1, 1)
    rows = f.trajectory(bits, 1, 1)
    for i, row in enumerate(rows[1:], 1):
        q = machine.advance(q)
        if q != f.encode(machine.edges, *row) or (q == start) != (i == len(rows)-1):
            raise ValueError(('orbit', bits, i))
    return dict(width=bits, all_starts=count, orbit_steps=len(rows)-1)


def observe(bits, rows, k):
    mask = (1 << k)-1
    a, b = rows[0][:2]
    short = one_addition(k, a & mask, b & mask)
    # Both traces contain the instant of reflection. The short head reflects
    # immediately, whereas the long one first traverses the hidden columns.
    def visible(row):
        return row[0] & mask, row[1] & mask, row[3] & 2

    for j in range(2*k+1):
        t = j if j < k else j+2*(bits-k)
        if visible(short[j]) != visible(rows[t]):
            raise ValueError(('observer', bits, k, a, b, j))
    if visible(rows[k]) != visible(rows[2*bits-k]):
        raise ValueError('Hidden excursion failed to restore carry')
    return any(visible(x)[:2] != visible(y)[:2] for x, y in zip(short, rows))


def verify(bits):
    mask = (1 << bits)-1
    seen, periods = set(), Counter()
    comparisons = mismatches = halves = 0
    for start in product(range(mask+1), repeat=2):
        if start in seen:
            continue
        path = []
        pair = start
        while pair not in seen:
            seen.add(pair)
            path.append(pair)
            rows = one_addition(bits, *pair)
            for k in range(1, bits):
                mismatches += observe(bits, rows, k)
                comparisons += 1
            pair = rows[-1][:2]
        if pair != start:
            raise ValueError('Unexpected transient')
        p = len(path)
        periods[p] += 1
        for i, (a, b) in enumerate(path):
            if p != f.period(bits, a, b):
                raise ValueError(('period', bits, a, b))
            if p % 2:
                continue
            factor = (a | b) & -(a | b)
            x, y = a//factor, b//factor
            if p == 6:
                x, y = y, x+y
            toggles = tuple((v & 1) << (bits-1) for v in (x, y))
            if path[(i+p//2) % p] != (a ^ toggles[0], b ^ toggles[1]):
                raise ValueError(('half', bits, a, b))
            halves += 1
    return dict(width=bits, pairs=len(seen), cycles=sum(periods.values()),
                periods=dict(sorted(periods.items())), half_checks=halves,
                projections=comparisons, same_step_differences=mismatches)


def sensor(bits):
    record = fib_sensor.shortest(bits)
    graph = f.Circuit(bits)
    for pair, word in zip(record['pairs'], record['signals']):
        q = f.encode(graph.edges, *pair)
        for expected in word:
            if graph.decode(q)[1] >> (bits-1) != int(expected):
                raise ValueError(('witness', bits, pair))
            q = graph.advance(q, 2*bits)
    return record


def study():
    return dict(direct=[direct(n, n <= 5) for n in range(1, 9)],
                sensor=[sensor(n) for n in range(1, 9)],
                orbits=[verify(n) for n in range(1, 9)])


if __name__ == '__main__':
    data = study()
    f.DATA.write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
    print(data['direct'])
    print(data['orbits'][-1])
