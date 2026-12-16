"""R333–337. Two pulses generated inside a finite binary seed."""
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from math import comb

from experiments.matter.formation import classify, settle, starter
from experiments.matter.inverter import CYCLE, frames, sweep

SOURCES = {
    'short': ('111000101100001001', '101100101001001001'),
    'move': ('000000001000011011001111000011', '000000001100011011001011000011'),
    'spaced': ('0010010010101010010010000100000000010001',
               '1001010010101000100100100001000000010000'),
    'single': ('000010010010101010100010010000100100010001',
               '000010010010101010100010000100100100010001'),
}
DISTANCE = 12


def packet(times):
    """Preregistered R279 timing for a receiver at phase 0 at u=0."""
    return len(times) == 2 and times[0] % 6 == 4 and times[1] == times[0]+4


def vacant(seed, times):
    return all(2*t+1 >= len(seed) or seed[2*t+1] == '0' for t in times)


@lru_cache(maxsize=4096)
def receive(times, phase=0):
    """Exact response, including the tail. Phases extrapolated to u=0."""
    s = CYCLE[phase]
    outputs = []
    end = times[-1]+1 if times else 0
    for u in range(end):
        s, y = sweep(s, int(u in times))
        if y:
            outputs.append(u)
    t, _, (m, units), late = settle(s)
    outputs.extend(end+i for i in late)
    return tuple(outputs), tuple((v, (p-t-end) % 6) for v, p in m), tuple(units)


def null_hits(seed):
    """Conditional expected count for one trial in the original window."""
    slots = [t for t, b in enumerate(seed[1::2]) if b == '0']
    valid = sum(t % 6 == 4 and t+4 in slots for t in slots)
    return Fraction(valid, comb(len(slots), 2))


def census(n=9):
    groups = []
    for _ in range(2):
        groups.append((Counter(), Counter(), Counter()))
    for i in range(4**n):
        w = format(i, '0%db' % (2*n))
        d = classify(w)
        times = tuple(d['escaped'])
        clean = len(d['molecules']) == 1 and not d['units']
        for c, starts, phases in groups[:1 if '11' in w else 2]:
            c['total'] += 1
            c['maxWait'] = max(c['maxWait'], d['wait'])
            if clean and not times:
                phases[d['molecules'][0][1]] += 1
            if len(times) != 2:
                continue
            c['two'] += 1
            c['hits'] += packet(times)
            if not (clean and vacant(w, times)):
                continue
            c['strict'] += 1
            a, b = times
            if b == a+4:
                starts[a] += 1
            if b < n:
                c['inside'] += 1
                c['insideHits'] += packet(times)
                c['expected'] += null_hits(w)
            if packet(times):
                if receive(times) != ((b+1,), ((1, 2),), ()):
                    raise ArithmeticError('Receiver mismatch')
                c['strictHits'] += 1
    for c, starts, phases in groups:
        c['joint'] = sum(count*phases[(n+4-t) % 6] for t, count in starts.items())
    return groups


def candidates(n, sparse=False):
    """Enumerate strict two-pulse sources. Reject irrevocable early escapes."""
    def visit(word, state, times, u):
        if u == n:
            t, _, (m, units), late = settle(state)
            if len(m) == 1 and not units and len(times)+len(late) == 2:
                v, p = m[0]
                yield word, times+tuple(n+i for i in late), (v+1-n, (p-n-t) % 6)
            return
        for pair in ('00', '01', '10', '11'):
            if sparse and ('11' in pair or (word.endswith('1') and pair[0] == '1')):
                continue
            s, y = sweep(pair[0]+state, int(pair[1]))
            if y and (pair[1] == '1' or len(times) == 2):
                continue
            yield from visit(word+pair, s, times+(u,) if y else times, u+1)
    yield from visit('', '', (), 0)


def pairs(n, sparse=False):
    """Match both residues, counts in each direction and the R333 response."""
    groups = defaultdict(lambda: ([], []))
    for w, times, residue in candidates(n, sparse):
        out, m, units = receive(times)
        if units or m != ((1, 2),) or (out and not packet(times)):
            continue
        key = residue, w[::2].count('1'), w[1::2].count('1')
        groups[key][int(bool(out))].append((w, times))
    for zero, one in groups.values():
        for w0, t0 in zero:
            for w1, t1 in one:
                yield sum(a != b for a, b in zip(w0, w1)), w0, w1, t0, t1


def audit():
    """Reduce all two-pulse delays to 36 exact cases, without a time cutoff."""
    fired, silent = [], []
    for p, form in enumerate(CYCLE):
        state, y = sweep(form, 1)
        if y:
            raise ArithmeticError('First pulse escaped')
        # A six-step silent cycle starts immediately after the first pulse.
        original = state
        for _ in range(6):
            state, y = sweep(state, 0)
            if y:
                raise ArithmeticError('Unexpected pulse in a free cycle')
        if state != original:
            raise ArithmeticError('Delay reduction failed')
        for gap in range(1, 7):
            out, m, units = receive((p, p+gap))
            if len(m) != 1 or units:
                continue
            if out:
                fired.append((p, gap, out, m))
            elif m == ((1, 2),):
                silent.append((p, gap))
    if fired != [(4, 4, (9,), ((1, 2),))] or silent != [(1, 2)]:
        raise ArithmeticError('Two-pulse classification changed')
    return dict(cases=36, fired=fired, silent=silent)


def tape(source, phase=0, bypass=False, end=60):
    """Assemble horizontally, then measure the complete input and output cuts."""
    left = -2*DISTANCE
    before = ['0']*(-left)
    if not bypass:
        for x in starter(DISTANCE, phase):
            before[x-left] = '1'
    seed = ''.join(before)+source
    rows = list(frames(seed, end))
    cuts = []
    for v in (7, 20):
        times = []
        for h in range(v, len(rows)):
            signal = rows[h].get(h-2*v+1-left, 0)
            if signal == 2:
                raise ArithmeticError('Cut crossed an occupied group')
            if signal:
                times.append(h-v)
        cuts.append(times)
    d = classify(seed)
    n = len(seed)//2
    # Transform from local coordinates of the combined seed to the source frame.
    m = [(v+DISTANCE, (p-n) % 6) for v, p in d['molecules']]
    units = [v+DISTANCE for v in d['units']]
    emitted = [t-DISTANCE for t in d['escaped']]
    if cuts[0] != classify(source)['escaped'] or cuts[1] != emitted:
        raise ArithmeticError('Incomplete trace or a disturbed receiver')
    return dict(rows=[sorted((x+left, c) for x, c in row.items()) for row in rows],
                pulses=cuts[0], output=cuts[1], molecules=m, units=units)


def experiment(kind='single', bit=1, phase=0, bypass=False):
    if (type(kind) is not str or kind not in SOURCES or type(bit) is not int
            or bit not in (0, 1) or type(phase) is not int or phase not in range(6)
            or type(bypass) is not bool):
        raise ValueError('Выберите источник, бит и одну из шести фаз M.')
    w0, w1 = SOURCES[kind]
    source = SOURCES[kind][bit]
    result = tape(source, phase, bypass)
    result.update(source=source, changed=[i for i in range(len(w0)) if w0[i] != w1[i]])
    return result


if __name__ == '__main__':
    print(audit())
    print(census())
    print(sorted(pairs(9)))
