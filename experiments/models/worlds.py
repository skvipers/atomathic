"""Exhaustive search over two alternating pair maps on a binary line."""

import argparse
import csv
from collections import Counter
from itertools import product
from pathlib import Path

from experiments.paths import DATA_DIR


MAPS = tuple("".join(p) for p in product("0123", repeat=3))


def encode(bits):
    """Bit zero is the leftmost cell, at an even position."""
    if not bits or set(bits) - set("01"):
        raise ValueError("Ожидается непустая строка из 0 и 1")
    return int(bits[::-1], 2)


def decode(state, width):
    return format(state, f"0{width}b")[::-1]


def layer(code, width, offset):
    """Compile a pair map, operating on all disjoint pairs at once."""
    if code not in MAPS or width < 2 or width % 2:
        raise ValueError("Нужны три цифры 0–3 и положительная чётная длина")
    full = (1 << width) - 1
    mask = (full // 3) << offset
    # Truth-table masks for 01, 10, 11. The output of 00 is always 00.
    a, b, c = [mask if int(d) & 2 else 0 for d in code]
    d, e, f = [mask if int(digit) & 1 else 0 for digit in code]

    def apply(state):
        x = state & mask
        y = ((state >> 1) | (state << (width - 1))) & mask
        both = x & y
        left = (y & ~x & a) | (x & ~y & b) | (both & c)
        right = (y & ~x & d) | (x & ~y & e) | (both & f)
        return left | ((right << 1) & full) | (right >> (width - 1))

    return apply


def line(code, seed, ticks):
    """An isolated seed with sufficient padding for the entire light cone."""
    first, second = code.split("-")
    margin = 2 * ticks + 2
    width = 2 * margin + len(seed) + len(seed) % 2
    even = layer(first, width, 0)
    odd = layer(second, width, 1)
    state = encode(seed) << margin
    yield state
    for _ in range(ticks):
        state = odd(even(state))
        yield state


def cycles(edges):
    """Return nonempty fixed points, maximum period and a witness on that cycle."""
    seen = [0] * len(edges)
    fixed = longest = witness = 0
    for start in range(len(edges)):
        if seen[start]:
            continue
        node = start
        path = []
        while not seen[node]:
            path.append(node)
            seen[node] = len(path)
            node = edges[node]
        if seen[node] > 0:
            period = len(path) + 1 - seen[node]
            if period == 1 and node:
                fixed += 1
            if period > longest:
                longest, witness = period, node
        for node in path:
            seen[node] = -1
    return fixed, longest, witness


def rings(width):
    states = range(1 << width)
    even = {k: list(map(layer(k, width, 0), states)) for k in MAPS}
    odd = {k: list(map(layer(k, width, 1), states)) for k in MAPS}
    for a, first in even.items():
        for b, second in odd.items():
            edges = [second[x] for x in first]
            fixed, period, start = cycles(edges)
            yield f"{a}-{b}", fixed, period, decode(start, width), len(set(edges)) == len(edges)


def scaling(code):
    """Infer a growth factor from 2 frames. Reject on the first failed doubling."""
    total = 0
    for n, state in enumerate(line(code, "1", 255), 1):
        total += state.bit_count()
        if n & (n - 1):
            continue
        if n == 2:
            factor = total
            if factor <= 2:
                return None
        if n > 2 and total != factor * previous:
            return None
        previous = total
    return factor


def collision(code):
    """Fit a piecewise linear count on the two sides of the diagonal x=y."""
    def counts(x, y):
        seed = "10" * x + "01" * y or "0"
        return [v.bit_count() for t, v in enumerate(line(code, seed, 32)) if t in (16, 32)]

    a = counts(1, 0)[0]
    b = counts(0, 1)[0]
    c = counts(1, 1)[0] - a - b
    for x, y in product(range(9), repeat=2):
        expected = a * x + b * y + c * min(x, y)
        if counts(x, y) != [expected, expected]:
            return ""
    return f"{a}:{b}:{c}"


def copies(state, seed):
    """Match the whole state against separated, phase-aligned exact copies."""
    pattern = encode(seed)
    window = (1 << (len(seed) + 1)) - 1
    positions = []
    while state:
        start = (state & -state).bit_length() - 1
        if start % 2 or (state >> start) & window != pattern:
            return []
        positions.append(start)
        state -= pattern << start
    return positions


def replication(code, seed):
    milestones = []
    gaps = []
    populations = {seed.count("1") * k for k in (2, 4, 8)}
    for t, state in enumerate(line(code, seed, 32)):
        if state.bit_count() not in populations:
            continue
        starts = copies(state, seed)
        if len(starts) == 2 << len(milestones) and len(milestones) < 3:
            milestones.append(t)
        if len(starts) == 2:
            gap = starts[1] - starts[0]
            if not gaps or gap > gaps[-1]:
                gaps.append(gap)
    return "/".join(map(str, milestones)) if len(milestones) == 3 else "", len(gaps)


SEEDS = ("11", "101", "111", "1011")


def survey(width, output):
    periods, factors = Counter(), Counter()
    repeated, separating = Counter(), Counter()
    operations = Counter()
    reversible = stable = 0
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["code", "width", "nonzero_fixed", "max_period", "cycle_seed",
                         "reversible", "factor", "collision_abc"] +
                        [s + suffix for s in SEEDS for suffix in ("_ticks", "_distance_records")])
        for code, fixed, period, start, bijective in rings(width):
            periods[period] += 1
            stable += bool(fixed)
            reversible += bijective
            factor = scaling(code)
            if factor:
                factors[factor] += 1
            operation = collision(code)
            if operation:
                operations[operation] += 1
            row = [code, width, fixed, period, start, int(bijective), factor or "", operation]
            for seed in SEEDS:
                ticks, records = replication(code, seed)
                row.extend([ticks, records])
                if ticks:
                    repeated[seed] += 1
                    separating[seed] += records >= 3
            writer.writerow(row)
    print(f"Кольцо из {width} клеток, миров {sum(periods.values())}, "
          f"обратимых {reversible}, с непустой неподвижной конфигурацией {stable}")
    print("Максимальный период → число миров", dict(sorted(periods.items())))
    print("Множитель активности → число миров", dict(sorted(factors.items())))
    print("Коэффициенты столкновений → число миров", dict(sorted(operations.items())))
    for seed in SEEDS:
        print(f"{seed}: 2, 4 и 8 копий в {repeated[seed]} мирах, "
              f"из них с ростом расстояния в {separating[seed]}")


def replay(code, seed, ticks, ring):
    if ring:
        first, second = code.split("-")
        width = len(seed)
        even, odd = layer(first, width, 0), layer(second, width, 1)
        state = encode(seed)
        frames = [state]
        for _ in range(ticks):
            state = odd(even(state))
            frames.append(state)
        left, right = 0, width
    else:
        frames = list(line(code, seed, ticks))
        union = 0
        for state in frames:
            union |= state
        left = max(0, (union & -union).bit_length() - 1)
        right = max(left + 1, union.bit_length())
    print("Такт  Частиц  Сумма  Лента")
    total = 0
    for t, state in enumerate(frames):
        total += state.bit_count()
        bits = decode(state >> left, right - left)
        print(f"{t:4}  {state.bit_count():6}  {total:5}  {bits.replace('0', '.')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Атлас парных автоматов")
    actions = parser.add_subparsers(required=True, dest="action")
    scan = actions.add_parser("scan", help="перебрать все 4096 миров")
    scan.add_argument("--width", type=int, default=10, choices=range(2, 15, 2))
    scan.add_argument("--output", type=Path, default=DATA_DIR / "worlds.csv")
    show = actions.add_parser("show", help="воспроизвести опыт")
    show.add_argument("code")
    show.add_argument("seed")
    show.add_argument("--ticks", type=int, default=16)
    show.add_argument("--ring", action="store_true")
    args = parser.parse_args()
    if args.action == "scan":
        survey(args.width, args.output)
    else:
        if not 0 <= args.ticks <= 4096:
            parser.error("Допустимо от 0 до 4096 тактов")
        try:
            replay(args.code, args.seed, args.ticks, args.ring)
        except ValueError as exc:
            parser.error(str(exc))
