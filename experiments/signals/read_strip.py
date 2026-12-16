"""R402, R403, R406, R408, R418, R421. A moving gap in a telescoping sum.

Only integer arithmetic and the original local rule are required. The
parameters of the proof need not have been discovered by a trusted solver.
"""
from functools import lru_cache
import gzip

from experiments.paths import CERTIFICATES
from experiments.matter.m_counter import A, block
from experiments.signals.read_bound import (START, ZERO, current_graph, distances, free_windows,
                        overlap, rectangles, require, stored_bound, tables,
                        verify_relaxation, words)
from experiments.matter.run_bound import build_potential, column, runs, weights

WEIGHTS = CERTIFICATES / 'strip_weights.txt'
WIDE = CERTIFICATES / 'strip_wide.txt.gz'


def source(path):
    if path.suffix == '.gz':
        return gzip.open(path, 'rt', encoding='ascii')
    return path.open('r', encoding='ascii')


def header(path):
    with source(path) as lines:
        version, width, *params = next(lines).split()
    require(version == 'STRIP-2' and width in ('5', '6'))
    values = tuple(map(int, params))
    require(len(values) >= 5 and len(values) % 2 == 1)
    return int(width), values[:5], tuple(zip(values[5::2], values[6::2]))


def load(path=WEIGHTS):
    width, data, _ = header(path)
    with source(path) as lines:
        next(lines)
        p, f, q, z, j = tables(lines, width)
    require(not z and not j)
    return *data, p, f, q


def ordinary(p, f, q, reward, width=5):
    """Interior inequalities and the sum over all possible free trains."""
    require(f['0'*(width-1), ZERO+'0'] == p['0'*width, ZERO] == 0)
    count = 0
    for (x, y, a, b), _ in rectangles(width):
        require(p[y]+f[a] >= p[x]+f[b], 'Negative interior balance')
        count += 1
    goals = free_windows(width)
    for g in goals:
        left, right = overlap(*g)
        # Within a free M only its first cell has six empty inputs.
        is_start = g[0][0] == '2' and g[1] == ZERO
        require(p[g]+reward*is_start <= q[left]-q[right], 'Unpaid molecule')
    return count, len(goals)


def repeat(tile, width):
    return (tile*((width+3)//4))[:width]


def released_keys(events, width):
    """P at the next time on the k windows newly included on the left."""
    for tile, h in events:
        updated = block(repeat(tile, width), h[0])[0]
        yield updated, h[1:]


def released(events, p, width=5):
    return sum(p[key] for key in released_keys(events, width))


def remainder(state, size, p, width=5):
    """The at most five windows to put back just before the final relaxation."""
    tile, h = state
    score = 0
    for _ in range(size):
        score += p[repeat(tile, width), h]
        h = column(int(tile[0]), h)[1]
        tile = tile[1:]+tile[0]
    return score


def borders(width):
    for x, y, c, far, events in current_graph()[1]:
        (tile, history), offset = x
        require(len(events) <= 6)
        left = repeat(tile, width-1), history+c
        right = repeat(tile[offset:]+tile[:offset], width-1), far
        yield x, y, left, right, tuple(released_keys(events, width))


def strip_edges(p, f, space, flux, width=5):
    """F at d and K, and P for each window crossed, charged exactly once."""
    e = weights()
    states, _ = current_graph()
    edges = []
    for x, y, a, b, cells in borders(width):
        price = f[a]-f[b]+sum(p[g] for g in cells)+flux*e[int(b[1], 3)]
        edges.append((x, y, price-space*len(cells)))
    return states, edges


def initial_terms(p, width):
    """Initial P on both ends and H to the left of the fixed cut K.

    Adding a full A inside the gap changes that H by exactly -1.
    For width 6 the construction needs m >= 2.
    """
    cut = width-1
    potential = build_potential(weights())[0]
    require(block(A, ZERO)[1] == ZERO)

    def evaluate(m):
        h = ZERO
        s = '0'*cut+A*m+'0'*cut
        total = stored = 0
        for i, c in enumerate(s[:cut+4*m]):
            z, out = column(int(c), h)
            if i < cut or i >= 4*m:
                total += p[s[i:i+width], h]
            else:
                stored += potential[h, out, z]
            h = out
        require(h == ZERO)
        return total, -stored-m

    shortest = (cut+3)//4
    result = evaluate(shortest)
    require(result == evaluate(shortest+1))
    return result


def spatial(p, f, space, flux, width=5):
    cut = width-1
    states, edges = strip_edges(p, f, space, flux, width)
    d = distances(states, edges, (START, -cut % 4))
    initial, correction = initial_terms(p, width)
    stored = stored_bound()
    # d_final = 4m - (cut+j). Retain the joint dependence on j and phase.
    offset = max(space*(cut+j)-d[state, r]-remainder(state, j, p, width)
                 for state, r in states for j in range(6) if j % 4 == r)
    return dict(states=len(states), edges=len(edges), initial=initial, stored=stored,
                correction=correction, offset=offset-initial+flux*(stored+correction))


def allowance(f, flux, slope, rate, width=5):
    """Bound sum F(input)+flux*G by slope*p + rate*T + a boundary cost.

    Consider the T unknown input bits, then account for the final six
    compulsory zero bits exactly, without charging them to the duration.
    """
    require(slope >= 0 and rate >= 0)
    states = tuple(words('01', 6))
    edges = []
    vacuum = '0'*(width-1)
    for h in words('01', 7):
        charge = f[vacuum, h]+flux*int(h.startswith('10'))
        edges.append((h[:6], h[1:], slope*int(h[-1])+rate-charge))
    d = distances(states, edges, ZERO)
    limits = []
    for s in states:
        tail = s+ZERO
        value = sum(f[vacuum, tail[i:i+7]]+flux*int(tail[i:i+2]=='10') for i in range(6))
        limits.append(value-d[s])
    return max(limits)


def boundary(f, flux, cap, rate, width=5, lines=()):
    states = tuple(words('01', 6))
    vacuum = '0'*(width-1)
    # A finite binary input or output, padded by zeros, is a closed path.
    for sign, cost in ((1, 0), (-1, cap)):
        edges = [(h[:6], h[1:], sign*f[vacuum, h]+cost*int(h[0]))
                 for h in words('01', 7)]
        distances(states, edges, ZERO)
    extra = allowance(f, flux, 0, rate, width)
    mix = tuple((a, b, allowance(f, flux, a, b, width)) for a, b in lines)
    require(all(a > 0 and b > 0 for a, b, _ in mix))
    return dict(cost=cap+flux, rate=rate, extra=extra, mix=mix)


def audit(path=WEIGHTS):
    verify_relaxation()
    width, _, lines = header(path)
    reward, space, flux, cap, rate, p, f, q = load(path)
    gain = reward+4*space-flux
    require(reward > 0 and gain > 0 and flux >= 0 and cap > 0 and rate > 0)
    require(all(weights()[int(h, 3)] == int(h.startswith('10')) for h in words('01', 7)))
    count, terminals = ordinary(p, f, q, reward, width)
    return dict(width=width, reward=reward, space=space, flux=flux, gain=gain, rectangles=count,
                terminals=terminals, **spatial(p, f, space, flux, width),
                **boundary(f, flux, cap, rate, width, lines))


@lru_cache(maxsize=2)
def constants(width=5):
    if width not in (5, 6):
        raise ValueError('Expected width 5 or 6')
    path = WEIGHTS if width == 5 else WIDE
    summary = audit(path)
    require(summary['width'] == width)
    # Keep only the 128 relevant boundary weights in the web process.
    f = load(path)[6]
    vacuum = '0'*(width-1)
    return summary, {(vacuum, h): f[vacuum, h] for h in words('01', 7)}


def charge(word, f, width=5):
    bits = ZERO+word+ZERO
    return sum(f['0'*(width-1), bits[i:i+7]] for i in range(len(bits)-6))


def applicable(m, width):
    if type(m) is not int or m < 1:
        raise ValueError('Expected positive m')
    if width is None:
        return (5,) if m == 1 else (5, 6)
    if width not in (5, 6) or 4*m < width-1:
        raise ValueError('The window is too wide for this length')
    return (width,)


def bound(m, word, width=None):
    """Upper bound on N_m, provided a larger length gives a different reply."""
    if type(word) is not str or set(word)-set('01'):
        raise ValueError('Expected a binary word')
    options = []
    for size in applicable(m, width):
        a, f = constants(size)
        fee = charge(word, f, size)+a['flux']*runs(word)
        allowed = m+(a['offset']+fee-a['gain']*m)//a['reward']
        options.append(dict(initial=m, width=size, fee=fee, max_molecules=allowed,
                            minimum_loss=m-allowed))
    return min(options, key=lambda x: x['max_molecules'])


def ceiling(a, b):
    return -(-a//b)


def recovery(m, steps=None, width=None, max_ratio=None):
    """Necessary costs if N_m >= m, optionally imposing T <= steps or T <= k*p.

    T includes the last input pulse, not the wait for the output and return.
    These are lower bounds. A prescribed time may itself be impossible.
    """
    if steps is not None and (type(steps) is not int or steps < 0):
        raise ValueError('Expected a nonnegative input duration')
    if max_ratio is not None and (type(max_ratio) is not int or max_ratio < 1):
        raise ValueError('Expected a positive integer ratio')
    pulses = duration = 1
    for size in applicable(m, width):
        a, _ = constants(size)
        needed = m*a['gain']-a['offset']
        pulses = max(pulses, ceiling(needed, a['cost']))
        duration = max(duration, ceiling(needed-a['extra'], a['rate']))
        for slope, rate, extra in a['mix']:
            duration = max(duration, ceiling(needed-extra, slope+rate))
            if steps is not None:
                pulses = max(pulses, ceiling(needed-extra-rate*steps, slope))
            if max_ratio is not None:
                pulses = max(pulses, ceiling(needed-extra, slope+rate*max_ratio))
    if max_ratio is not None:
        pulses = max(pulses, ceiling(duration, max_ratio))
    return dict(minimum_pulses=pulses, minimum_steps=max(duration, pulses))


if __name__ == '__main__':
    from experiments.signals.length_probe import PROBE
    for size in (5, 6):
        print(constants(size)[0])
    for m in (48, 4800, 10**6):
        print(m, bound(m, PROBE), recovery(m))
