"""R369. Symbolic evolution of an arbitrary long homogeneous counter.

A shape (p,s,r) denotes p + s**(m-debt) + r, up to leading zeros.
At a fixed time all but finitely many of the tiles in a long chain are equal.
This representation has no wrap-around. It keeps the true right boundary.
"""
from functools import lru_cache

from experiments.matter.formation import BLOCKS, settle
from experiments.matter.inverter import sweep
from experiments.signals.length_probe import A, block, bulk, measure

ROOT = ('', A, '')


def advance(shape, bit):
    """Update an unbounded family in one sweep. Return change of exponent,
    minimum number of repeated tiles consumed during this step, and output.
    """
    p, s, r = shape
    x, y = block(p, bit)
    prefix, nxt, pulse = bulk()[s, y]
    used = len(prefix)//4
    x += prefix
    diff = used
    while x.endswith(nxt):
        x = x[:-4]
        diff -= 1
    r, y = sweep(r, int(pulse))
    return (x.lstrip('0'), nxt, r), diff, used, y


def front(p, s):
    """At phase 3, factor out all free products from the leading boundary.
    Return the remaining prefix and the number of symbols cut before it.
    """
    if s not in ('2020', '0202'):
        raise ArithmeticError('Expected the phase-3 strobe')
    cells = p+s*3
    i = 0
    while i <= len(p)+3:
        if cells[i] in '01':
            i += 1
        elif cells[i:i+4] in BLOCKS:
            i += 4
        else:
            return cells[i:], i
    return '', i


def _factor(shape):
    p, s, r = shape
    rest, offset = front(p, s)
    if not rest:
        return 'stationary', 0, ''
    if rest[:3] != '200' or rest[3:] != ('20'*len(rest))[:len(rest)-3]:
        return None
    diff, tail = divmod(len(p)-offset-3, 4)
    return 'wave', diff, '2020'[:tail]+r


def factorization(word, budget=64, marker=''):
    """Prove a normal form for every m >= threshold, or return None.

    At the reported steps the *whole* tape, up to trailing zeros, is
    0^origin + lead + body + (2020)^(m-debt) + tail.
    lead and tail are free products and body is either empty or 200.
    The input is finished. early lists the pulses before this cut.
    """
    if (type(word) is not str or set(word)-set('01') or type(marker) is not str
            or set(marker)-set('012') or type(budget) is not int or budget < 0):
        raise ValueError('Expected binary input, a ternary suffix and a nonnegative budget')
    shape = ('', A, marker.rstrip('0'))
    debt, minimum, origin = 0, 1, 0
    early = []
    t = 0

    def send(bit):
        nonlocal shape, debt, minimum, t, origin
        old_length = len(shape[0])
        shape, diff, used, out = advance(shape, bit)
        minimum = max(minimum, debt+used)
        # advance discards leading zeros after merging identical tiles.
        origin += old_length+4*diff-len(shape[0])
        debt += diff
        if out:
            early.append(t)
        t += 1

    for b in word+'0'*((5-len(word)) % 6):
        send(b)
    for i in range(budget+1):
        split_at = _factor(shape)
        if split_at:
            break
        if i == budget:
            return None
        for _ in range(6):
            send('0')

    p, s, r = shape
    wave = split_at[0] == 'wave'
    body = '200' if wave else ''
    cells = p+s*3
    # Strip the shortest actual free prefix ending at the alternating
    # region or the first 200. No implicit zeros are allowed at this cut.
    i = 0
    while i < len(p):
        if cells[i] != '2':
            i += 1
        elif cells[i:i+4] in BLOCKS:
            i += 4
        else:
            break
    if not wave and cells[i] == '0':
        i += 1
    lead = cells[:i]
    diff, gap = divmod(len(p)-i-len(body), 4)
    tail = '2020'[:gap]+r
    for extra in (max(0, -diff), max(0, -diff)+1):
        if p+s*extra+r != lead+body+'2020'*(extra+diff)+tail:
            raise ArithmeticError('Unaligned boundary in normal form')
    if block(lead, '000000') != (lead, '000000'):
        raise ArithmeticError('Invalid free prefix')
    debt -= diff

    # The right end sees only zeros for as long as three further whole
    # tiles are available per period. Let it settle before using the law.
    wait, tail, _, late = settle(tail)
    for _ in range((-wait) % 6):
        tail, out = sweep(tail, 0)
        if out:
            raise ArithmeticError('Late signal in a free word')
    periods = (wait+5)//6
    early.extend(t+i for i in late)
    if wave:
        lead += ('2'+'0'*11)*periods
        debt += 3*periods
    return dict(kind=split_at[0], threshold=max(minimum, debt), steps=t+6*periods,
                front_steps=t, origin=origin, lead=lead, body=body, debt=debt,
                tail=tail, early=tuple(early))


def endpoint_certificate(word, budget=64):
    """Exact eventual output laws, or None if the normal form was not reached.

    Each entry (first_m, trace, later) describes m=first_m+3j. The common
    trace is unchanged, and the times in later receive a shift of 6j.
    """
    form = factorization(word, budget)
    if form is None:
        return None
    start = form['threshold']
    result = dict(kind=form['kind'], threshold=start, steps=form['front_steps'])
    if form['kind'] == 'wave':
        rows = []
        for m in range(start, start+3):
            q, r = divmod(m-form['debt'], 3)
            _, _, _, late = settle('200'+'2020'*r+form['tail'])
            times = tuple(form['steps']+6*q+i for i in late)
            rows.append((m, form['early'], times))
        result['rays'] = rows
    return result


def separates(word, first=False, budget=64):
    """Decide injectivity when a certificate exists. Silence is disallowed."""
    law = endpoint_certificate(word, budget)
    if law is None:
        return None
    if law['kind'] == 'stationary':
        return False
    traces = law['rays']
    if any(not late or (first and prefix) for _, prefix, late in traces):
        return False
    index = 0 if first else -1
    starts = [late[index] for _, _, late in traces]
    if len({s % 6 for s in starts}) < 3:
        return False
    seen = set()
    for m in range(1, law['threshold']):
        events = measure(m, word)['response']
        if not events:
            return False
        t = events[index]
        if t in seen or any(t >= s and (t-s) % 6 == 0 for s in starts):
            return False
        seen.add(t)
    return True


@lru_cache(maxsize=16384)
def _strobe(p, s):
    for _ in range(64):
        f = _factor((p, s, ''))
        if f:
            return f[0], f[2]
        for _ in range(6):
            (p, s, _), _, _, _ = advance((p, s, ''), '0')
    return None


def census(width=17):
    """Count all short queries by eventual front type. Omit the right boundary
    only for deciding whether the leading interface eventually stops or moves.
    """
    states = {('', A): 1}
    for _ in range(width):
        new = {}
        for (p, s), count in states.items():
            for bit in '01':
                (v, t, _), _, _, _ = advance((p, s, ''), bit)
                new[v, t] = new.get((v, t), 0)+count
        states = new
    hits = {'wave': 0, 'stationary': 0, 'undecided': 0}
    for (p, s), count in states.items():
        for _ in range((5-width) % 6):
            (p, s, _), _, _, _ = advance((p, s, ''), '0')
        found = _strobe(p, s)
        hits[found[0] if found else 'undecided'] += count
    return hits


@lru_cache(maxsize=16384)
def terminal_tests(tail):
    """Three necessary comparisons, modulo multiples of six steps."""
    wait, tail, _, _ = settle(tail)
    for _ in range(-wait % 6):
        tail, _ = sweep(tail, 0)
    outcomes = [settle('200'+'2020'*i+tail)[-1] for i in range(3)]
    if not all(outcomes):
        return False, False, False
    ends = tuple(len({trace[j] % 6 for trace in outcomes}) == 3 for j in (-1, 0))
    signatures = {tuple(t-6*(trace[0]//6) for t in trace) for trace in outcomes}
    return *ends, len(signatures) == 3


def terminal_times(tail):
    return terminal_tests(tail)[:2]


@lru_cache(maxsize=65536)
def eventual(shape, phase, full=False):
    """Necessary condition only. Small lengths and common early pulses omitted."""
    for _ in range((5-phase) % 6):
        shape = advance(shape, '0')[0]
    for _ in range(64):
        result = _factor(shape)
        if result:
            if result[0] == 'stationary':
                return ('stationary', False, False, False) if full else ('stationary', False, False)
            tests = terminal_tests(result[2])
            return ('wave', *tests) if full else ('wave', *tests[:2])
        for _ in range(6):
            shape = advance(shape, '0')[0]
    return ('undecided', False, False, False) if full else ('undecided', False, False)


def lower_bound(width):
    """All 2**width schedules including shorter ones padded with silence."""
    counts = {ROOT: 1}
    for _ in range(width):
        nxt = {}
        for shape, count in counts.items():
            for bit in '01':
                target = advance(shape, bit)[0]
                nxt[target] = nxt.get(target, 0)+count
        counts = nxt
    totals = dict(stationary=0, wave=0, undecided=0, possible_last=0, possible_first=0,
                  possible_full=0)
    for shape, count in counts.items():
        kind, last, first, full = eventual(shape, width % 6, full=True)
        totals[kind] += count
        totals['possible_last'] += count*last
        totals['possible_first'] += count*first
        totals['possible_full'] += count*full
    return dict(width=width, shapes=len(counts), **totals)


if __name__ == '__main__':
    from experiments.signals.length_probe import PROBE, FEWER, FIRST
    for word in (PROBE, FEWER, FIRST, '00011', '1'):
        print(len(word), endpoint_certificate(word), separates(word), separates(word, True))
    print(census(23))
