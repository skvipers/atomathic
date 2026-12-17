"""Two one-bit cameras on a ring with maximal first-tick empty count (R612)."""
from itertools import accumulate, combinations, product


def patterns(m):
    """Interleave two alternating m-cycles, one with a 00, the other with a 11."""
    if m < 3 or m % 2 == 0:
        raise ValueError("m must be odd and at least 3")
    for s, a, b in product(range(2), range(m), range(m)):
        yield tuple(((k - (a, b)[p]) % m % 2) ^ s ^ p
                    for k in range(m) for p in (0, 1))


def empty(word, i, t):
    return word[(i - t) % len(word)] == 0 and word[(i + t) % len(word)] == 1


def detours(m):
    return [(-1 if t == m - 2 else 0, 2 if t == 2 else 1)
            for t in range(1, m)]


def histories(words, route):
    return {tuple(empty(w, i, t) for t, pair in enumerate(route, 1) for i in pair)
            for w in words}


def fixed(m):
    """Find the earliest injective prefix and every winning distance."""
    words = list(patterns(m))
    # Keep tick 1 in the low bit, advance both cameras together.
    def movies(i):
        return [sum(empty(w, i, t) << (t - 1) for t in range(1, 2 * m))
                for w in words]

    first = movies(0)
    times = {}
    for d in range(1, m + 1):
        second = movies(d)
        lo, hi = 0, 2 * m  # sentinel for a collision over the entire period
        while hi - lo > 1:
            t = (lo + hi) // 2
            mask = (1 << t) - 1
            if len({(a & mask, b & mask) for a, b in zip(first, second)}) == len(words):
                hi = t
            else:
                lo = t
        times[d] = hi
    best = min(times.values())
    return best, {d for d, t in times.items() if t == best}


def prediction(m):
    n = (m - 1) // 2
    winners = {m - 1}
    if n % 2 == 0:
        winners.update((m - 3, n + 1))
    return 2 * m - 2 * ((n + 1) // 2), winners


def small_route_exists(m):
    """Exact search for m = 3, 5, 7. Each bit represents a pair still confused."""
    if m not in (3, 5, 7):
        raise ValueError("exhaustive search only for m = 3, 5, 7")
    pairs = list(combinations(patterns(m), 2))
    all_pairs = (1 << len(pairs)) - 1
    same = {}
    for t in range(1, m):
        for i in range(2 * m):
            same[t, i] = sum(1 << j for j, (a, b) in enumerate(pairs)
                             if empty(a, i, t) == empty(b, i, t))

    def masks(start):
        results = set()
        for steps in product((-1, 0, 1), repeat=m - 2):
            mask = all_pairs
            for t, i in enumerate(accumulate(steps, initial=start), 1):
                mask &= same[t, i % (2 * m)]
            results.add(mask)
        return results

    # Rotation fixes the first camera. Include every start for the second.
    left = masks(0)
    for d in range(2 * m):
        right = masks(d)
        if any(a & b == 0 for a in left for b in right):
            return True
    return False


if __name__ == "__main__":
    for m in range(3, 32, 2):
        result = fixed(m)
        assert result == prediction(m), (m, result)
        if m < 9:
            assert not small_route_exists(m)
        else:
            assert len(histories(patterns(m), detours(m))) == 2 * m * m
        print(f"m={m}, fixed={result}, moving by m-1: {m >= 9}")
