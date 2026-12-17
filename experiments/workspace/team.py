"""R618. Exact allocation of a recurring batch to three interchangeable people."""
from itertools import combinations_with_replacement, permutations

LINKS = tuple(permutations(range(3), 2))


def profile(batch):
    drafted = [0] * 3
    reviewed = [0] * 3
    peers = [set() for _ in range(3)]
    for i, j in batch:
        drafted[i] += 1
        reviewed[j] += 1
        peers[i].add(j)
        peers[j].add(i)
    return tuple((d, r, len(p)) for d, r, p in zip(drafted, reviewed, peers))


def loads(batch, draft, review, switch, contact):
    return tuple(d * draft + r * review + (2 * switch if d and r else 0) + p * contact
                 for d, r, p in profile(batch))


def optimize(draft=8, review=6, switch=1, contact=0):
    if any(type(x) is not int or x < 0 for x in (draft, review, switch, contact)):
        raise ValueError("use nonnegative whole minutes")
    if min(draft, review) == 0:
        raise ValueError("preparation and review take positive time")
    winners = []
    best = None
    for batch in combinations_with_replacement(LINKS, 6):
        peak = max(loads(batch, draft, review, switch, contact))
        if best is None or peak < best:
            best, winners = peak, []
        if peak == best:
            winners.append(batch)
    return best, winners


if __name__ == "__main__":
    from collections import Counter

    for params in [(8, 6, s, 0) for s in range(16)] + [(4, 6, 8, 0)]:
        peak, winners = optimize(*params)
        kinds = Counter(tuple(sorted(profile(b))) for b in winners)
        print(params, peak, len(winners), kinds)
