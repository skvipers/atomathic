"""R356–357, R359, R361–362. Sharp product bound for binary horizontal words."""
from functools import lru_cache
from itertools import product

from experiments.matter.formation import BLOCKS, classify, potential
from experiments.matter.m_counter import block
from experiments.matter.m_link import RULE
from experiments.matter.run_bound import ZERO, column, verify, weights


def _check(condition):
    if not condition:
        raise ArithmeticError('Product bound certificate failed')


def local_loss(a, x, h, e):
    """One instance of the seven-letter inequality in R278."""
    before, _ = column(a, x[:6])
    after, y = column(a, x)
    return (e[int(x, 3)]-e[int(y, 3)]+h[x[1:], y[1:], after]
            -h[x[:6], y[:6], before])


def audit():
    """Charge each RL in the direction word, with arbitrary zero gaps."""
    verify()
    h, e = potential(), weights()
    # Possible first three outputs of any column of a binary seed. An L
    # crossing an empty gap leaves empty columns behind it, so close under
    # the extra map column(0, future) as well.
    future = ['000']
    for w in future:
        images = [column(a, b+w[:2])[1] for a, b in product((0, 1), '01')]
        images.append(column(0, w)[1])
        for z in images:
            if z not in future:
                future.append(z)
        _check(local_loss(1, '0001'+w, h, e) == 1)
    # Scan pairs from right to left. Carry the first six outgoing symbols.
    # Flag 1 means the nearest nonempty cell to the right moves left.
    start = ZERO, 0
    queue = [start]
    seen = {start}
    edges = []
    for src in queue:
        history, left = src
        for a, b in product((0, 1), repeat=2):
            x = str(b)+history
            z, y = column(a, x[:6])
            hit = int(a and (b or left))
            cost = e[int(x, 3)]-h[x[:6], y, z]-a-b+hit
            if hit and x.startswith('000'):
                cost -= 1
            dst = y, int(not a and (b or left))
            edges.append((src, dst, cost))
            if dst not in seen:
                queue.append(dst)
                seen.add(dst)
    scores = {start: 0}
    for _ in queue:
        old = scores.copy()
        for src, dst, cost in edges:
            if src in old:
                v = old[src]+cost
                scores[dst] = max(v, scores.get(dst, v))
        if old == scores:
            break
    _check(set(scores) == seen and scores[start] == 0)
    _check(all(scores[src]+cost <= scores[dst] for src, dst, cost in edges))
    _check(max(scores.values()) == 0)
    return dict(futures=len(future), states=len(queue), edges=len(edges))


def products(seed):
    d = classify(seed)
    escape = d['escaped']
    count = sum(i == 0 or t > escape[i-1]+1 for i, t in enumerate(escape))
    return len(d['molecules'])+len(d['units'])+count


def directions(seed):
    return ''.join('RL'[i % 2] for i, c in enumerate(seed) if c == '1')


def _partial_free(s):
    """Could this be the beginning of a free state without isolated units?"""
    while s:
        if s[0] == '0':
            s = s[1:]
        elif len(s) < 4:
            return any(tile.startswith(s) for tile in BLOCKS)
        elif s[:4] in BLOCKS:
            s = s[4:]
        else:
            return False
    return True


def rigidity_certificate():
    """Equality m=k-1 forces a single L, then a pair of legal front shapes."""
    h, e = potential(), weights()

    @lru_cache(None)
    def step(a, x):
        return (str(RULE[3*int(a)+int(x[0])][1]),
                column(int(a), x)[1], local_loss(int(a), x, h, e))

    # The first two columns of R^r L^l. The word starts six steps before the
    # first collision. A total loss >1 or two adjacent pulses excludes equality.
    roots = [('1'+c, ZERO, 0, 0) for c in '01']
    seen = set(roots)
    for s, w, n, cost in roots:
        _check(n < 2 or w != ZERO or not _partial_free(s))
        for bit in '01':
            if bit == '1' and w[-1] == '1':
                continue
            x, after, charge = w+bit, '', cost
            for c in s:
                z, x, loss = step(c, x)
                after += z
                charge += loss
            nxt = (after, w[1:]+bit, min(2, n+int(bit)), charge)
            if charge <= 1 and nxt not in seen:
                roots.append(nxt)
                seen.add(nxt)

    # Which binary prefixes can still be efficient with one incoming L?
    prefixes = set()
    for r in map(''.join, product('01', repeat=5)):
        s = '1'+r
        x = ZERO+'1'+'0'*24
        loss = 0
        for a in s:
            c, hist = a, ''
            for i in range(len(x)-6):
                c, _, delta = step(c, x[i:i+7])
                loss += delta
            _, hist = column(int(a), x)
            x = hist
        if loss <= 1:
            prefixes.add(('1'+r)[:5])
    _check(prefixes == {'10000', '10001', '10010', '10100'})
    construction_certificate()
    return len(seen), sorted(prefixes)


def write_bits(bits, gap=1, pad=0):
    """One bit per front. Distances are measured leftwards from the last R."""
    if (not isinstance(bits, str) or set(bits)-set('01') or type(gap) is not int
            or type(pad) is not int or min(gap, pad) < 0):
        raise ValueError('Expected binary digits and nonnegative pair counts')
    offsets = [0]+[4*i+3-int(b) for i, b in enumerate(bits)]
    span = offsets[-1]
    row = ['0']*(2*(span+gap+1+pad))
    for v in offsets:
        row[2*(span-v)] = '1'
    row[2*(span+gap)+1] = '1'
    return ''.join(row)


def read_phases(phases, elapsed=None):
    """elapsed is measured from the step immediately after the RL encounter.
    With an unknown epoch one absolute bit is lost, except on a single M.
    """
    if not phases or any(p not in range(6) for p in phases):
        raise ValueError('Expected phases of at least one M')
    if len(phases) == 1:
        if elapsed is not None and phases[0] != elapsed % 6:
            raise ValueError('Wrong phase for this epoch')
        return ''
    if phases[-2] != phases[-1]:
        raise ValueError('Last two phases must agree')
    p = list(phases[:-1])
    if elapsed is not None:
        p.insert(0, elapsed % 6)
    diffs = [(a-b) % 6 for a, b in zip(p, p[1:])]
    if any(d not in (0, 3) for d in diffs):
        raise ValueError('Phases do not encode a word')
    return ''.join(str(d//3) for d in diffs)


def optimal_seed(m, close=False):
    """Exactly m+1 nonadjacent ones; m synchronized M in phase 4 at u=25n."""
    if type(m) is not int or m < 1:
        raise ValueError('Expected a positive number of M')
    shorter = m > 1 and close
    bits = ('1' if shorter else '0')+'0'*(m-2) if m > 1 else ''
    return write_bits(bits, gap=1, pad=1 if shorter else 4)


def shortest(m, phase=4, sparse=True):
    """Fewest whole pairs among minimum-weight synchronous seeds at u=25n."""
    if type(m) is not int or m < 1 or type(phase) is not int or not 0 <= phase < 6:
        raise ValueError('Expected m>0 and a phase from 0 to 5')
    words = ['0'*(m-1)]
    if m > 1:
        words.append('1'+'0'*(m-2))
    return min((write_bits(w, int(sparse), (phase-3*w.count('1')) % 6)
                for w in words), key=len)


def construction_certificate():
    z = '000000'
    # Advancing the front releases the same 2 one block to the right.
    for front, time in [('2001', 6), ('2010', 9)]:
        quiet = '0'*time
        _check(block(front+'0', quiet) == ('20002', quiet))
        _check(block('0001', quiet) == ('0001', quiet))
        _check(block('2000', z) == ('2000', z))
    return True


def triple_count(n, sparse=False):
    """All triples at u=25n. j is the index of the last, left-moving unit."""
    return sum(max(0, j-d+1-int(sparse))
               for d, phase in [(2, 3), (3, 0)]
               for j in range((n+phase-5) % 6, n, 6))


if __name__ == '__main__':
    print(audit(), rigidity_certificate())
    for m in range(1, 7):
        seed = shortest(m)
        print(m, seed, classify(seed)['molecules'])
