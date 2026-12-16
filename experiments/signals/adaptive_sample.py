"""R415, R422 and R424. Exact adaptive sampling with no initial phase.

Only the recording times are adaptive. The physical query QUINT is repeated
without changing any of its input bits. Use --verify to exclude 174 steps.
"""
from functools import lru_cache
from itertools import combinations
import sys

from experiments.signals.phase_sync import PERIOD, rotations, signatures
from experiments.signals.pulse_budget import require

# On the path that has not seen a pulse yet, use these times in order.
PREFIX = (0, 3, 6, 11, 14, 16, 19, 21, 24, 27, 30, 32, 35, 38, 40, 43, 45, 48, 51, 53,
          56, 59, 62, 64, 67, 69, 72, 74, 75, 77, 80, 83, 84, 86, 88, 91, 93, 96, 98,
          109, 129, 140)
HORIZON = 175
COST = 43

# Constraint of finishing in the first 100 steps. As before, times after
# the first recorded one are chosen by the branching logic below.
FAST = (0, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 19, 21, 23, 24, 25,
        27, 29, 31, 33, 35, 36, 38, 40, 42, 44, 46, 48, 50, 52, 54, 56, 58, 59, 61,
        63, 64, 65, 66, 67, 68, 69, 71, 73, 74, 75, 76, 77, 78, 79, 82, 84, 89,
        92, 93, 94, 95, 97)


def variants():
    """Two periods suffice for the exact termination-time search."""
    return tuple((m, x | (x << PERIOD)) for m, _, x in rotations())


def split(cases, t):
    zero, one = [], []
    for item in cases:
        (one if item[1] >> t & 1 else zero).append(item)
    return tuple(zero), tuple(one)


def builder(end):
    """Build a bounded-depth decision tree or return None for impossibility.

    A leaf is a length m. An internal vertex contains an absolute time and
    its two children. Only informative bits need be considered.
    """
    @lru_cache(maxsize=None)
    def decide(cases, start, budget):
        lengths = {m for m, _ in cases}
        if len(lengths) == 1:
            return next(iter(lengths))
        if not cases or len(lengths) > (1 << budget):
            return None
        # The next sample must be no later than the last available
        # distinction of every two rivals. Waiting costs no samples.
        last = end
        for (m, x), (n, y) in combinations(cases, 2):
            if m != n:
                last = min(last, ((x ^ y) & ((1 << end)-1)).bit_length())
                if last <= start:
                    return None
        for t in range(start, last):
            zero, one = split(cases, t)
            if not zero or not one:
                continue
            left = decide(zero, t+1, budget-1)
            if left is None:
                continue
            right = decide(one, t+1, budget-1)
            if right is not None:
                return t, left, right
        return None
    return decide


@lru_cache(maxsize=2)
def tree(fast=False):
    end, cost, prefix = (100, 63, FAST) if fast else (HORIZON, COST, PREFIX)
    decide = builder(end)
    cases = variants()
    branches = []
    for i, t in enumerate(prefix, 1):
        cases, positive = split(cases, t)
        branch = decide(positive, t+1, cost-i)
        require(branch is not None)
        branches.append((t, branch))
    require({m for m, _ in cases} == {5})
    node = 5
    for t, branch in reversed(branches):
        node = t, node, branch
    return node


def read(sample, fast=False):
    """Read only the needed bits from a function of absolute time."""
    node = tree(fast)
    times = []
    while isinstance(node, tuple):
        t, left, right = node
        times.append(t)
        node = right if sample(t) else left
    return node, times


def audit(fast=False):
    max_samples, last = 0, 0
    for m, mask in variants():
        length, times = read(lambda t: mask >> t & 1, fast)
        require(m == length and times == sorted(set(times)))
        max_samples = max(max_samples, len(times))
        last = max(last, times[-1])
    require((max_samples, last+1) == ((63, 100) if fast else (COST, HORIZON)))
    return max_samples, last+1


def coverings():
    """Enumerate all circular hitting sets of size <= 42, up to rotation."""
    cap = 42
    masks = []
    for row in signatures()[:4]:
        points = [4*i % PERIOD for i in row]
        masks.append(sum(1 << (max(points)-t) for t in points))
    require(tuple(m.bit_length()-1 for m in masks) == (25, 37, 4, 13))
    # Encode the last 13 bits, least significant is newest. Keep triples
    # already completed. Hang the 25- and 37-step tests on the traversal.
    width = 13
    mod = 1 << width
    low = [s for s in range(mod) if all((s>>j) & masks[2] for j in range(width-4))]
    index = {x:i for i,x in enumerate(low)}
    rank = [s.bit_count()*mod+s for s in low]
    result = set()
    for initial, head in enumerate(low):
        if head.bit_count()*PERIOD > cap*width:
            continue
        def target(x):
            if x%mod not in index:
                return -1
            j = index[x%mod]
            if rank[j]<rank[initial] or not x&masks[3]:
                return -1
            return j
        edges = [(target(2*s),target(2*s+1)) for s in low]
        # Minimum number of ones on a path of a given length back to head.
        inf = PERIOD+1
        cost = [[inf]*(len(low)+1)]
        cost[0][initial] = 0
        for _ in range(PERIOD):
            prev = cost[-1]
            cost.append([a if a < b else b for i,j in edges
                         for a,b in [(prev[i], prev[j]+1)]]+[inf])
        def advance(s,w,n,k):
            if s<0 or cost[PERIOD-n][s]+k>cap:
                return
            if n==PERIOD:
                word = w>>width
                # Check all shifted constraints, including the wraparound.
                bits = (word<<PERIOD) | word
                if all((bits>>i) & a for i in range(PERIOD) for a in masks):
                    chose = [76*i%PERIOD for i in range(PERIOD) if word>>(PERIOD-1-i)&1]
                    result.add(min(tuple(sorted((i-x)%PERIOD for i in chose)) for x in chose))
                return
            x,y = edges[s]
            if (n+width<25 or (w*2)&masks[0]) and (n+width<37 or (w*2)&masks[1]):
                advance(x,w*2,n+1,k)
            advance(y,w*2+1,n+1,k+1)
        advance(initial,head,0,0)
    return result


def finishes_early(covers, end=HORIZON-1):
    """Try every chronological order of a 42-element zero-branch cover.

    Each time is either a residue or the same residue one period later.
    Select postponed times from last to first. If the first one occurs
    on a postponed sample, all earlier times only matter as a set.
    """
    require(PERIOD <= end < 2*PERIOD)
    decide = builder(end)
    data = variants()
    full = (1 << end)-1
    period = (1 << PERIOD)-1

    def eligible(mask):
        # If even the earliest possible first hit has no later difference
        # from a singleton with a pulse here, postponing cannot help.
        for m, x in data:
            if m != 5:
                hit = x & mask
                require(hit != 0)
                first = hit & -hit
                other = x & full & ~(first | (first << PERIOD))
                if other < first:
                    return False
        return True

    def feasible(early, mask, stop):
        cases = data
        for i, k in enumerate(early, 1):
            cases, positive = split(cases, k)
            if decide(positive, k+1, COST-i) is None:
                break
        else:
            return True

        # The failing positive branch at k cannot be repaired by only
        # delaying a later time. Its earlier answers and budget would
        # remain identical.
        for t in early:
            if t > k or t+PERIOD >= stop:
                break
            hit = 1 << t
            positives = tuple(row for row in data if row[1] & mask == hit)
            if decide(positives, t+PERIOD+1, COST-len(early)) is None:
                continue
            if feasible(tuple(j for j in early if j != t), mask ^ hit, t+PERIOD):
                return True
        return False

    for shape in covers:
        mask = sum(1 << i for i in shape)
        for _ in range(PERIOD):
            if eligible(mask):
                early = tuple(i for i in range(PERIOD) if mask >> i & 1)
                if feasible(early, mask, end):
                    return True
            mask = (mask << 1 & period) | (mask >> (PERIOD-1))
    return False


def fast_bound(end):
    """The all-zero path must hit a union no later than its last difference.

    Use only constraints that leave two possible positions. Partition into
    40 cliques of the resulting graph and exclude one omission per clique.
    """
    if end == 101:
        # All positions 0..100.
        parts = [(100,), (0, 25), (1, 2)]
        parts += [(i, i+1) for i in range(26, 56, 2)]
        parts += [(i, i+53, i+75) for i in range(3, 25)]
    elif end == 102:
        # If time 0 is skipped, use the previous case by rotation.
        # If sampled, time 101 repeats it. Restrict to 1..100.
        parts = [(100,), (55,), (1, 2)]
        parts += [(i, i+1) for i in range(25, 55, 2)]
        parts += [(i, i+53, i+75) for i in range(3, 25)]
    else:
        raise ValueError('Expected 101 or 102 steps')
    require(len(parts) == 40)
    require(sorted(p for part in parts for p in part) == list(range(end-101, 101)))
    full = (1 << end)-1
    edges = [0]*end
    for (m, x), (n, y) in combinations(variants(), 2):
        if m == n:
            continue
        last = ((x ^ y) & full).bit_length()
        mask = ((1 << last)-1) & (x | y)
        if mask.bit_count() == 2:
            i, j = (mask & -mask).bit_length()-1, mask.bit_length()-1
            edges[i] |= 1 << j
            edges[j] |= 1 << i
    require(all(edges[i] >> j & 1 for part in parts for i, j in combinations(part, 2)))

    def transversal(groups):
        if not groups:
            return True
        options = min(groups, key=int.bit_count)
        rest = [g for g in groups if g != options]
        while options:
            v = (options & -options).bit_length()-1
            options ^= 1 << v
            if transversal([g & ~edges[v] for g in rest]):
                return True
        return False

    require(not transversal([sum(1 << i for i in part) for part in parts]))
    return True


def verify():
    audit()
    audit(True)
    fast_bound(101)
    fast_bound(102)
    result = coverings()
    require(len(result) == 22 and {len(s) for s in result} == {42})
    require(not finishes_early(result))
    return True


if __name__ == '__main__':
    print(audit(), audit(True))
    if '--verify' in sys.argv:
        print(verify())
