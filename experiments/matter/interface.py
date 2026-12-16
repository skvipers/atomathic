"""R341, R352–354. Two finite rows at pitches 9 and 8, or 9 and 10."""
from functools import lru_cache

from experiments.matter.formation import settle
from experiments.matter.inverter import CYCLE, sweep
from experiments.matter.rhythm import interval, require

PAIRS, FEED = 22, 195
LENGTH, PERIOD = PAIRS*9, FEED*4


def seed(m):
    """State at u=8, when the first extra pulse is about to meet the boundary."""
    return ''.join(CYCLE[(3+3*j)%6].ljust(9, '0') for j in range(m)).rstrip('0')


def positions(m, n):
    return [9*i for i in range(2-2*m, 2)] + [9+8*i for i in range(1, n+1)]


@lru_cache(maxsize=23)
def orbit(m):
    """Tables indexed by the number of already consumed pulses. Shift is in v."""
    if not 0 <= m <= PAIRS:
        raise ValueError('Reduce the interface first')
    s = seed(m)
    offset = 0
    table = []
    before = {}
    while s not in before:
        before[s] = len(table)
        nxt, out, peak = interval(s, 4)
        table.append((s, offset, tuple(out), peak+offset))
        trimmed = nxt.lstrip('0')
        offset += len(nxt)-len(trimmed)
        s = trimmed
        require(len(table) <= FEED+1)
    first = before[s]
    return table, first, len(table)-first, offset-table[first][1]


def audit():
    # The first block leaves every later pair entirely untouched, even if
    # the drive stops halfway. Include any growth that occurs during silence.
    s = seed(PAIRS)
    peak = 0
    for _ in range(FEED):
        t, free, (nodes, _), late = settle(s)
        require(free and not late)
        tmp = s
        for _ in range(t):
            tmp = sweep(tmp, 0)[0]
            peak = max(peak, len(tmp))
        if nodes:
            peak = max(peak, nodes[-1][0]+4)
        s, events, width = interval(s, 4)
        peak = max(peak, width)
        require(not events)
    require(not s and peak <= LENGTH and PERIOD%6 == 0)
    kinds = {'pass': [], 'absorb': [], 'divide': []}
    empty = []
    for m in range(PAIRS):
        table, first, length, drift = orbit(m)
        cycle = table[first:]
        signals = sum(len(row[2]) for row in cycle)
        if length == 7:
            require(drift == 6 and signals == 1)
            kinds['divide'].append(m)
        elif cycle[0][0]:
            require(length == drift == 1 and signals == 0)
            kinds['absorb'].append(m)
        else:
            require(length == signals == 1 and not drift)
            kinds['pass'].append(m)
        # With no remaining inputs, the first nonzero cell survives forever.
        for n, (state, _, events, _) in enumerate(table):
            if not state:
                empty.append((m,n))
            if events:
                break
    require(empty == [(0, 0), (20, 194)])
    require(kinds['pass'] == [0,20,21] and kinds['absorb'] == [2])
    return dict(peak=peak, empty=empty, kinds=kinds)


def vanished(m, n):
    q, r = divmod(m, PAIRS)
    return (r == 0 and n == FEED*q) or (r == 20 and n == FEED*q+194)


def scatter(m, n):
    """Return all products. Large regular subsets are arithmetic progressions.

    Output u is relative to the first possible extra pulse, u=8. Positions
    are exact v values. Phases are given at u=8+4*n+wait.
    """
    if type(m) is not int or type(n) is not int or m < 0 or n < 0:
        raise ValueError('Expected nonnegative integers')
    blocks = min(m//PAIRS, n//FEED)
    span, time = blocks*LENGTH, blocks*PERIOD
    p, count = m-blocks*PAIRS, n-blocks*FEED
    table, first, length, drift = orbit(min(p, PAIRS))
    complete, remainder = divmod(max(0, count-first), length)
    stop = min(first, count)+remainder
    s, v = table[stop][:2]
    shift = span+v+complete*drift
    wait, _, (mol, units), late = settle(s)
    groups = [(shift+i,j) for i,j in mol]
    right = [shift+i for i in units]
    # (start, step, count), relative to u=8.
    signals = []
    for i, (_, _, events, _) in enumerate(table[:min(first, count)]):
        signals.extend((time+4*i+t, 0, 1) for t in events)
    for i, (_, _, events, _) in enumerate(table[first:]):
        copies = complete+int(i < remainder)
        if copies:
            signals.extend((time+4*(first+i)+t, 4*length, copies) for t in events)
    signals.extend((4*n+t, 0, 1) for t in late)
    # The unchanged tail starts at an even index. Its phases alternate.
    tail = max(0, p-PAIRS)
    return dict(blocks=blocks, wait=wait, molecules=groups, units=right, signals=signals,
                tail=(span+LENGTH, (3+4*n+wait)%6, tail),
                totalM=len(groups)+tail, totalOut=sum(row[2] for row in signals),
                empty=not (groups or right or signals or tail))


def expand(data):
    """Only for small controls with an explicit tape."""
    groups = data['molecules'].copy()
    start, phase, count = data['tail']
    groups.extend((start+9*i,(phase+3*i)%6) for i in range(count))
    signals = sorted(u+k*step for u,step,n in data['signals'] for k in range(n))
    return groups, data['units'], signals


def small_audit():
    """R354. One regular pair absorbs three pulses at spacing d=5 mod 6."""
    for before, after in [('2121', '012'), ('012', '02'), ('02', '')]:
        state, out, width = interval(before, 5)
        require(state == after and not out and width <= 9)
        state, out, width = interval(after, 6, False)
        require(state == after and not out and width <= 9)
    # No uniform first two pulses exhaust the one-pair receiver silently.
    for d in range(1, 13):
        state = CYCLE[(d-1)%6]
        log = []
        for i in range(2):
            state, events, _ = interval(state, d)
            log.extend(events)
            if not i:
                require((not state) == (d%6 == 1))
            if d >= 7:
                require(interval(state, 6, False)[:2] == (state, []))
        require(state or log)
    return True


def subtract(a, b, d=5):
    """Signed residue of a row of a pairs and a row of 3b single units."""
    if any(type(x) is not int or x < 0 for x in (a, b, d)) or d%6 != 5:
        raise ValueError('Expected nonnegative a, b and d = 5 mod 6')
    pitch = 2*d-1
    used = min(a, b)
    return dict(pitch=pitch, left=(used*pitch, pitch, a-used),
                right=(3*used*d, d, 3*(b-used)))


@lru_cache(maxsize=2)
def motif(large):
    """Uninterrupted collision in one block, in (v,u) coordinates."""
    s = seed(22) if large else '2121'
    d, dose = (4,195) if large else (5,3)
    rows = [s]
    for t in range(d*dose):
        s, y = sweep(s, int(t%d == 0))
        require(not y)
        rows.append(s)
    require(not s)
    return rows


def experiment(a=5, b=3, large=False):
    """Literal dynamics for the lab. Read the sign only from observed products."""
    if (type(a) is not int or type(b) is not int or type(large) is not bool
            or not 0 <= a <= 12 or not 0 <= b <= 12):
        raise ValueError('Оба числа должны быть целыми от 0 до 12.')
    size, dose, d = (22,195,4) if large else (1,3,5)
    pitch = 9
    # The lab also displays a single reaction block at its actual scale.
    if large:
        info = scatter(a*size, b*dose)
        mol, units, out = expand(info)
        require(not units)
    else:
        s = ''.join(CYCLE[(d-1+j*pitch)%6].ljust(pitch, '0') for j in range(a)).rstrip('0')
        out = []
        for i in range(b*dose):
            s, events, _ = interval(s, d)
            out.extend(i*d+t for t in events)
        wait, _, (mol, units), late = settle(s)
        require(not wait and not units and not late)
    require(not (mol and out) and len(mol)%size == len(out)%dose == 0)
    return dict(molecules=[v for v,_ in mol], signals=out, result=len(mol)//size-len(out)//dose,
                pitch=pitch, size=size, dose=dose, spacing=2*d, motif=motif(large))


if __name__ == '__main__':
    print(audit())
    for example in ((20,194), (22,195), (22,196), (22*10**50+2,195*10**50+10)):
        print(example, scatter(*example))
