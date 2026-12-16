"""R371–373, R377, R379, R383–384, R386, R389. Cost of a length-dependent reply.

The integers in read_weights.txt are only a candidate proof. The checker
calculates every local transition again, using the original ternary rule.
No LP solver, waiting-time cutoff or maximum query size is involved.
"""
from collections import Counter
from functools import lru_cache
from itertools import product

from experiments.paths import CERTIFICATES
from experiments.matter.formation import BLOCKS, audit as verify_relaxation
from experiments.matter.m_counter import A, block
from experiments.matter.run_bound import ZERO, build_potential, column, runs, weights

WEIGHTS = CERTIFICATES / 'read_weights.txt'
VAC = '00000', ZERO
EMPTY = '0000', ZERO+'0'
START = A, ZERO


def require(ok, message='Invalid readout bound certificate'):
    if not ok:
        raise ArithmeticError(message)


def words(abc, n):
    return map(''.join, product(abc, repeat=n))


@lru_cache(maxsize=None)
def histories(n):
    """Closed under one column from every binary history of this height."""
    queue = list(words('01', n))
    seen = set(queue)
    for h in queue:
        for c in range(3):
            y = column(c, h)[1]
            if y not in seen:
                seen.add(y)
                queue.append(y)
    return tuple(sorted(seen))


def cuts(tile, width=5):
    """Four cuts in a synchronized free chain of the indicated phase."""
    word = tile*(width//4+2)
    return [(word[i:i+width], block(tile[:i], ZERO)[1]) for i in range(4)]


def free_windows(width=5):
    """Allow arbitrary gaps, free units, phases and cuts inside a final M."""
    goals = set()

    def extend(cells, history):
        if len(cells) >= width:
            goals.add((cells[:width], history))
        else:
            for tile in ('0', '1', *BLOCKS):
                extend(cells+tile, history)

    extend('', ZERO)
    for tile in BLOCKS:
        for i in range(1, 4):
            extend(tile[i:], block(tile[:i], ZERO)[1])
    return goals


def overlap(cells, history):
    return (cells[:-1], history), (cells[1:], block(cells[:1], history)[1])


def local_rule():
    """One column at seven consecutive times, including the loss of R278."""
    e = weights()
    p = build_potential(e)[0]
    table = {}
    for c in '012':
        for h in histories(7):
            before = column(int(c), h[:6])[0]
            after, y = column(int(c), h)
            loss = (e[int(h, 3)]-e[int(y, 3)]
                    +p[h[1:], y[1:], after]-p[h[:-1], y[:-1], before])
            require(loss >= 0)
            table[c, h] = str(column(int(c), h[0])[0]), y, loss
    return table


def rectangles(width=5):
    """All width-by-seven tests, with the sum of the local R278 losses."""
    table = local_rule()
    for s in words('012', width):
        for h in histories(7):
            updated, out, loss = '', h, 0
            for i, c in enumerate(s):
                z, out, amount = table[c, out]
                updated += z
                loss += amount
                if i == 0:
                    first = out
            yield ((s, h[:-1]), (updated, h[1:]), (s[:-1], h), (s[1:], first)), loss


def motion():
    """Advance the first difference between histories four columns apart.

    At time t, the unvisited region at time t-6 still has periodic cells.
    Append one input at the frontier. Follow every simultaneous difference
    until two histories separated by four columns agree again.
    """
    allowed = set(histories(7))
    states = [START]
    reached = set(states)
    transitions = {}
    for s, past in states:
        require(block(s, past)[1] == past)
        for c in '012':
            h = past+c
            if h not in allowed:
                continue
            tile, crossed = s, []
            seen = set()
            while block(tile, h)[1] != h:
                require((tile, h) not in seen, 'Unbounded simultaneous advance')
                seen.add((tile, h))
                crossed.append((tile, h))
                h = column(int(tile[0]), h)[1]
                tile = tile[1:]+tile[0]
            target = block(tile, h[0])[0], h[1:]
            if target not in reached:
                states.append(target)
                reached.add(target)
            transitions[s, past, c] = target, tuple(crossed)
    return transitions


def load(path=WEIGHTS):
    """Dense P and F by history, sparse Q, Z (price), J (front potential)."""
    source = iter(path.read_text('ascii').splitlines())
    cap, distance, time = map(int, next(source).split())
    return cap, distance, time, *tables(source)


def tables(source, size=5):
    """Read the common P, F and Q format also used in the strip proof."""
    p, f, q, z, j = (Counter() for _ in range(5))
    for label, table, width, n in [('P', p, size, 6), ('F', f, size-1, 7)]:
        keys = histories(n)
        for s in words('012', width):
            tag, cells, *raw = next(source).split()
            require((tag, cells) == (label, s) and len(raw) == len(keys))
            table.update({(s, h): int(v) for h, v in zip(keys, raw) if v != '0'})
    for line in source:
        tag, s, h, v = line.split()
        table = {'Q': q, 'Z': z, 'J': j}[tag]
        require((s, h) not in table)
        table[s, h] = int(v)
    return p, f, q, z, j


def initial(p):
    """Four empty columns before the chain and the final cut through A."""
    require(sum(p[k] for k in cuts(A)) >= 0)
    return end_windows(p)


def end_windows(p):
    """Sum on v < 0 and v >= 4(m-1), independent of m."""
    require(p[VAC] == 0)
    s = '0000'+A+'0000'
    h = ZERO
    total = 0
    for i in range(8):
        total += p[s[i:i+5], h]
        h = column(int(s[i]), h)[1]
    require(h == ZERO)
    return total


def audit(path=WEIGHTS):
    verify_relaxation()
    cap, space, time, p, f, q, z, j = load(path)
    gain = 4*space-9*time
    require(cap > 0 and space > 0 and time >= 0 and gain > 0)
    require(min(z.values(), default=0) >= 0)
    require(f[EMPTY] == 0 and all(f['0000', h] >= 0 for h in words('01', 7)))
    binary = {h: f['0000', h] for h in words('01', 7)}
    require(all(v == 0 or '11' in h for h, v in binary.items()))
    require(12*max(binary.values()) <= 5*cap, 'Fee exceeds doublet allowance')
    start = initial(p)
    goals = free_windows()
    for g in goals:
        left, right = overlap(*g)
        require(p[g] <= q[left]-q[right], 'Unpaid final packing')

    steps = motion()
    places = set()
    states = set()
    longest = 0
    for (s, past, _), (target, events) in steps.items():
        states.add((s, past))
        places.update(events)
        longest = max(longest, len(events))
        require(sum(z[k] for k in events) >= space*len(events)-time
                + j[s, past]-j[target], 'Unpaid advance')
    require(all(t in states for t, _ in steps.values()))

    count = 0
    for (x, y, a, b), loss in rectangles():
        payment = z[a] if x[0][0] == x[0][-1] else 0
        require(p[y]-p[x]+f[a]-f[b]+cap*loss >= payment, 'Unpaid rectangle')
        count += 1
    return dict(rectangles=count, terminals=len(goals), states=len(states),
                steps=len(steps), marks=len(places), longest=longest,
                cap=cap, space=space, time=time, gain=gain, initial=start,
                fluctuation=max(j[t] for t in states)-j[START],
                span=max(j[t] for t in states)-min(j[t] for t in states))


@lru_cache(maxsize=1)
def _constants():
    proof = audit()
    return proof, load()[4]


def bound(m, word):
    """Upper bound when at least one longer chain gives a different output.

    Outputs are compared as infinite bit streams, padding by silence.
    An identical output at all larger lengths invalidates the premise.
    """
    if type(m) is not int or m < 1 or not isinstance(word, str) or set(word)-set('01'):
        raise ValueError('Expected positive m and a binary word')
    a, f = _constants()
    bits = ZERO+word+ZERO
    fee = sum(f['0000', bits[i:i+7]] for i in range(len(bits)-6))
    offset = (9*a['space'] + (len(word)+6)*a['time'] + a['fluctuation']
              + fee - a['initial'])
    divisor = 5*a['cap']
    loss = max(0, (a['gain']*m-offset+divisor-1)//divisor)
    return dict(initial=m, runs=runs(word), fee=fee, offset=offset,
                minimum_loss=loss, max_products=m+runs(word)-loss)


def current(s, past, c, offset):
    """History arriving at a fixed four-cell cut beyond the whole advance.

    offset = (cut - d) mod 4. At time t-6 the suffix still repeats.
    After the advance the seven-bit *ternary* history repeats as well.
    """
    u = past+c
    for _ in range(7):
        if block(s, u)[1] == u:
            return block(s[:offset], u)[1]
        u = column(int(s[0]), u)[1]
        s = s[1:]+s[0]
        offset = (offset-1) % 4
    raise ArithmeticError('Excessive simultaneous advance')


def current_graph():
    """Track only the phase of a fixed cut relative to the moving frontier."""
    transitions = motion()
    source = START, 0
    queue = [source]
    seen = {source}
    edges = []
    for state, offset in queue:
        s, past = state
        for c in '012':
            if (s, past, c) not in transitions:
                continue
            target, events = transitions[s, past, c]
            after = target, (offset-len(events)) % 4
            if after not in seen:
                queue.append(after)
                seen.add(after)
            far = current(s, past, c, offset)
            edges.append(((state, offset), after, c, far, events))
    return queue, edges


def distances(states, edges, start, all_starts=False):
    """Shortest paths. The edge check excludes all negative cycles."""
    d = {s: 0 for s in states} if all_starts else {start: 0}
    for _ in range(len(states)-1):
        fresh = d.copy()
        for x, y, cost in edges:
            if x in d and (y not in fresh or d[x]+cost < fresh[y]):
                fresh[y] = d[x]+cost
        if d == fresh:
            break
        d = fresh
    require(len(d) == len(states), 'Missing vertex in the path bound')
    require(all(d[y] <= d[x]+cost for x, y, cost in edges), 'Unpaid cycle')
    require(d[start] == 0 or all_starts, 'Invalid source distance')
    return d


def path_bound(states, edges, start, all_starts=False):
    """Smallest path cost. Every unlimited wait is covered by the final inequalities."""
    return -min(distances(states, edges, start, all_starts).values())


def stored_bound():
    """Upper bound on the sum of H in an arbitrary unfinished horizontal strip."""
    potential = build_potential(weights())[0]
    edges = []
    states = histories(6)
    for h in states:
        for c in range(3):
            z, u = column(c, h)
            edges.append((h, u, -potential[h, u, z]))
    return path_bound(states, edges, ZERO, all_starts=True)


def flow_audit(proof, prices, space=1380, flux=1840):
    """R386/389. No adjustment for elapsed time, only for the energy at one cut."""
    e = weights()
    require(all(e[int(h, 3)] == int(h.startswith('10')) for h in words('01', 7)))
    states, steps = current_graph()
    edges = []
    for x, y, _, h, events in steps:
        cost = sum(prices[v] for v in events)+flux*e[int(h, 3)]-space*len(events)
        edges.append((x, y, cost))
    fluctuation = path_bound(states, edges, (START, 0))
    stored = stored_bound()
    gain = 4*space-flux
    require(space > 0 and flux >= 0 and gain > 0)
    offset = 9*space+flux*(stored-1)+fluctuation-proof['initial']
    return dict(states=len(states), edges=len(edges), fluctuation=fluctuation, stored=stored,
                space=space, flux=flux, gain=gain, offset=offset, cost=5*proof['cap']+flux)


@lru_cache(maxsize=1)
def flow():
    return flow_audit(_constants()[0], load()[6])


def max_length(pulses):
    """Upper bound on distinguishable m with return, regardless of waiting (R389)."""
    if type(pulses) is not int or pulses < 0:
        raise ValueError('Expected a nonnegative pulse count')
    if not pulses:
        return 0
    f = flow()
    return (pulses*f['cost']+f['offset'])//f['gain']


def gap_limit(pulses):
    """Earlier exponential bound via separate pauses (R384), superseded by R389."""
    if type(pulses) is not int or pulses < 0:
        raise ValueError('Expected a nonnegative pulse count')
    if not pulses:
        return 0
    a, _ = _constants()
    # Four times (space - 9*time/4). Use integers even for huge clocks.
    gain = a['gain']
    overhead = 2*a['span'] + 41*a['time']
    total = 2*(5*a['cap']*pulses-a['initial']) + overhead*pulses
    # 2*(space-9*time/4)*(4*m-9) <= total*(4*space/gain)**(pulses-1).
    num = 2*total*(4*a['space'])**(pulses-1)
    den = gain**pulses
    return (num+9*den)//(4*den)


def recovery_budget(m, steps=None):
    """Necessary costs for exact reading with at least m M restored.

    The query may be adaptive. The number of steps runs from the initial
    diagonal through the last nonzero input. Waiting for the reply is free.
    """
    if type(m) is not int or m < 1:
        raise ValueError('Expected positive m')
    if steps is not None and (type(steps) is not int or steps < 0):
        raise ValueError('Expected a nonnegative input duration')
    a, _ = _constants()
    fee = 5*a['cap']
    fixed = 9*a['space'] + 6*a['time'] + a['fluctuation'] - a['initial']
    remaining = a['gain']*m-fixed
    slope = 2*a['time']+fee
    duration = max(0, (2*remaining-fee+slope-1)//slope)
    f = flow()
    hi = max(1, (m*f['gain']-f['offset']+f['cost']-1)//f['cost'])
    pulses = hi
    if steps is not None:
        pulses = max(pulses, (remaining-a['time']*steps+fee-1)//fee)
    return dict(minimum_steps=max(duration, hi), minimum_pulses=pulses)


if __name__ == '__main__':
    from experiments.signals.length_probe import PROBE
    print(audit(), flow())
    for m in (1, 48, 480, 4800, 48000):
        print(bound(m, PROBE))
