"""R423, R425. Adaptive readout with one adversarial substitution.

A query is always the periodic R398 word, with unknown phase. Choosing a
recording time cannot modify the physical lattice. The search for the upper
bound is heuristic. The independent lower bound uses every available split.
"""
from functools import lru_cache
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from experiments.paths import CERTIFICATES, NATIVE
from experiments.signals.phase_sync import PERIOD, rotations, signatures
from experiments.signals.pulse_budget import require

PROGRAM = CERTIFICATES / 'noisy_tree.txt'
SOURCE = NATIVE / 'double_cover.cpp'
COST, HORIZON = 78, 207
PREFIX = (0, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22,
          23, 24, 25, 27, 29, 30, 32, 33, 35, 36, 38, 39, 41, 42, 44, 45, 47, 48, 50,
          51, 53, 54, 56, 57, 59, 60, 62, 63, 65, 66, 68, 69, 71, 72, 74, 75, 77,
          78, 80, 81, 83, 84, 86, 87, 89, 90, 92, 93, 95, 96, 98, 99, 102, 104, 127, 180)


def load(path=PROGRAM):
    """Nodes 1..5 mean answers. Node 0 denotes an impossible branch."""
    nodes = [None]*6
    for line in path.read_text('ascii').splitlines():
        t, left, right = map(int, line.split())
        require(0 <= t < HORIZON and 0 <= left < len(nodes) and 0 <= right < len(nodes))
        nodes.append((t, left, right))
    return nodes


@lru_cache(maxsize=1)
def program():
    return load()


def read(sample, nodes=None):
    if nodes is None:
        nodes = program()
    index, times = len(nodes)-1, []
    while index > 5:
        t, left, right = nodes[index]
        require(not times or t > times[-1])
        times.append(t)
        index = right if sample(t) else left
    return index or None, times


def audit(nodes=None):
    """One flip can first diverge only at a time on the clean branch."""
    total = max_cost = last = 0
    for m, _, mask in rotations():
        def trial(error=None):
            def sample(t):
                return (mask >> (t % PERIOD) & 1) ^ (t == error)
            answer, times = read(sample, nodes)
            require(answer == m, 'Wrong noisy length')
            return times

        clean = trial()
        for case in [clean]+[trial(t) for t in clean]:
            total += 1
            max_cost = max(max_cost, len(case))
            last = max(last, case[-1])
    require((max_cost, last+1) == (COST, HORIZON))
    return dict(records=total, samples=max_cost, duration=last+1)


def covers():
    """All multiplicity words of length 101 and weight 76, up to rotation."""
    # The C++ graph imposes the two triples. Check their actual locations
    # after multiplication by 4, then check the other two lengths as well.
    for row, pattern in zip(signatures()[2:4], ({0, 3, 4}, {0, 4, 13})):
        scaled = {4*i % PERIOD for i in row}
        require({t-min(scaled) for t in scaled} == pattern)
    with TemporaryDirectory() as root:
        exe = Path(root)/'double_cover.exe'
        subprocess.run(['g++', '-O3', '-std=c++17', str(SOURCE), '-o', str(exe)], check=True)
        words = subprocess.check_output([str(exe)], text=True).splitlines()
    require(len(words) == 4)
    for row in words:
        values = list(map(int, row))
        require(len(values) == PERIOD and sum(values) == 76)
        require(all(sum(values[(k+t) % PERIOD] for t in pattern) >= 2
                    for k in range(PERIOD) for pattern in signatures()[:4]))
        for start in range(PERIOD):
            yield sorted(i+j*PERIOD for i in range(PERIOD)
                         for j in range(values[(i+start) % PERIOD]))


def members(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length()-1
        mask ^= bit


def single(mask):
    """Candidates are grouped by m. Each block contains 101 rotations."""
    return not mask or ((mask & -mask).bit_length()-1)//PERIOD == (mask.bit_length()-1)//PERIOD


class Search:
    def __init__(self, end):
        self.end = end
        self.all = (1 << (5*PERIOD))-1
        self.rows = [sum(x << i for i in range(0, end, PERIOD)) & ((1 << end)-1)
                     for _, _, x in rotations()]
        self.on = [sum(1 << i for i, x in enumerate(self.rows) if x >> j & 1)
                   for j in range(PERIOD)]
        self.last = [[bytearray(len(self.rows)) for _ in self.rows] for _ in range(3)]
        for i, x in enumerate(self.rows):
            for j, y in enumerate(self.rows[:i]):
                diff = x ^ y
                for matrix in self.last:
                    size = diff.bit_length()
                    matrix[i][j] = matrix[j][i] = size
                    if size:
                        diff ^= 1 << (size-1)

    def split(self, u, v, t):
        """u retains its error allowance, v has used it. Return (one, zero)."""
        yes = self.on[t % PERIOD]
        a, b = u & yes, v & yes
        return (a, b | (u ^ a)), (u ^ a, (v ^ b) | a)

    def latest(self, u, v):
        """Last possible first measurement, plus one, for all rival pairs."""
        cases = list(members(u | v))
        last = self.end
        for pos, k in enumerate(cases):
            e = u >> k & 1
            for j in cases[:pos]:
                if k//PERIOD != j//PERIOD:
                    last = min(last, self.last[e+(u >> j & 1)][k][j])
        return last

    def forced_ok(self, prefix, stop):
        """A not-yet-fixed time t with t+period >= stop cannot be delayed.

        At such a time the earliest possible prefix excludes the most cases.
        Removing earlier zero observations can only give the receiver less
        information about which candidates can produce a first one here.
        """
        u, v = self.all, 0
        tests = []
        for t in prefix:
            hit, (u, v) = self.split(u, v, t)
            if t+PERIOD >= stop:
                tests.append((t, hit))
        for t, (u, v) in reversed(tests):
            # A whole period distinguishes sequences even if one of two
            # different lengths still has a spare error. All pairs of
            # rotations of different lengths are at distance at least two.
            if t+1+PERIOD <= self.end:
                v = 0
            if self.latest(u, v) <= t+1:
                return False
        return True

    def possible(self):
        """Exact impossibility test for a 206-step horizon."""
        @lru_cache(maxsize=None)
        def resolve(u, v, start, budget):
            if single(u | v):
                return True
            if budget < 1 or (u and budget < 2) or (not single(u) and budget < 3):
                return False
            last = self.latest(u, v)
            for t in range(start, min(last, start+PERIOD)):
                one, zero = self.split(u, v, t)
                if (u, v) in (one, zero):
                    continue
                if (resolve(*one, t+1, budget-1) and resolve(*zero, t+1, budget-1)):
                    return True
            return False

        def test(prefix, stop):
            if not self.forced_ok(prefix, stop):
                return False
            if len(prefix) < 72:
                # The last five tests alone will exclude every shape. A
                # surviving candidate would invalidate this short proof.
                return True
            for earlier, t in last_choices(prefix, stop):
                u, v = self.all, 0
                for j in earlier:
                    _, (u, v) = self.split(u, v, j)
                hit, _ = self.split(u, v, t)
                if resolve(*hit, t+1, COST-len(prefix)) and test(earlier, t):
                    return True
            return False

        return any(test(p, self.end) for p in covers() if p[-1] < self.end)


def last_choices(prefix, stop):
    """Fix the final time in every possible way, leaving earlier times free.

    prefix lists the earliest occurrences of each residue, with multiplicity.
    For a repeated residue move its last occurrence. The remaining copies
    then still occupy their earliest possible positions.
    """
    top = prefix[-1]
    if top < stop:
        yield prefix[:-1], top
    taken = set(prefix)
    for i, t in enumerate(prefix):
        if t+PERIOD in taken:
            continue
        for delayed in range(t+PERIOD, stop, PERIOD):
            if delayed > top:
                yield prefix[:i]+prefix[i+1:], delayed


def build():
    """Find a concrete program for the upper bound. No claim of exhaustion."""
    search = Search(HORIZON)
    nodes, index = [None]*6, {}
    first_four = (1 << (4*PERIOD))-1

    def store(t, left, right):
        item = t, left, right
        if item not in index:
            index[item] = len(nodes)
            nodes.append(item)
        return index[item]

    def weight(case):
        u, v = case
        if single(u | v):
            return 0
        rest = 4*(u & first_four).bit_count()+(v & first_four).bit_count()
        return 500*rest+4*u.bit_count()+v.bit_count()

    @lru_cache(maxsize=None)
    def attempt(u, v, start, budget):
        if single(u | v):
            mask = u | v
            return 1+(mask.bit_length()-1)//PERIOD
        if budget < 1 or (u and budget < 2) or (not single(u) and budget < 3):
            return None
        last = HORIZON if start+201 <= HORIZON else search.latest(u, v)
        choices = []
        seen = set()
        for t in range(start, min(last, start+PERIOD)):
            one, zero = search.split(u, v, t)
            if (u, v) in (one, zero) or (budget < 8 and one in seen):
                continue
            seen.add(one)
            a, b = weight(one), weight(zero)
            choices.append((max(a, b), min(a, b), t, one, zero))
        if budget >= 14:
            choices = choices[:max(1, (HORIZON-start)//(budget+1))]
        width = PERIOD if budget <= 6 else 3 if budget <= 9 else 2 if budget <= 13 else 1
        for _, _, t, one, zero in sorted(choices)[:width]:
            right = attempt(*one, t+1, budget-1)
            if right is None:
                continue
            left = attempt(*zero, t+1, budget-1)
            if left is not None:
                return store(t, left, right)
        return None

    history = []
    u, v = search.all, 0
    for pos, t in enumerate(PREFIX, 1):
        one, (u, v) = search.split(u, v, t)
        branch = attempt(*one, t+1, COST-pos)
        require(branch is not None, f'No continuation after sample {pos}')
        history.append((t, branch))
    node = 5
    for t, branch in reversed(history):
        node = store(t, node, branch)
    require(node == len(nodes)-1)
    audit(nodes)
    return nodes


def save(path):
    nodes = build()
    with Path(path).open('x', encoding='ascii', newline='\n') as f:
        for t, left, right in nodes[6:]:
            f.write(f'{t} {left} {right}\n')


def verify():
    result = audit()
    require(not Search(HORIZON-1).possible(), 'The short exclusion proof failed')
    return result


if __name__ == '__main__':
    if '--build' in sys.argv:
        save(sys.argv[sys.argv.index('--build')+1])
    else:
        print(verify() if '--verify' in sys.argv else audit())
