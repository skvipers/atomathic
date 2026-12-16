"""R316. The two receiver shapes can be swapped with no changes to the input."""
from functools import lru_cache
from itertools import product

from experiments.matter.adder_cost import PHASE, FLUSH, digit, pulses
from experiments.matter.adder_depth import READ, RELAY, TRIGGER, wire
from experiments.matter.increment import CLOCK, RECEIVER, transmit

# '2' (index 0) inserts a low zero. '2121' (index 1) starts with carry 1.
GATE = ('31543', '132013', '4031015', '4201', '1240531', '50415')
GATE_AT = (2, 3, 3, 1, 5, 2)
MARK = RELAY[3]
FRAME = MARK + '1?1023121'


def clocks(word):
    return ''.join(CLOCK[int(k)] for k in word)


def build():
    """Three envelopes with identical duration. No receiver choice is read here."""
    regular, conditional = [], []
    for k in FRAME:
        if k == '?':
            regular.append(clocks(READ[:2])+'?'*192+clocks(READ[3:]))
            conditional.append('0'*(7*48+192))
            continue
        j = int(k)
        left = TRIGGER[j]-GATE_AT[j]
        size = max(len(RELAY[j]), left+len(GATE[j]))*48
        regular.append(clocks(RELAY[j]).ljust(size, '0'))
        conditional.append(('0'*(48*left)+clocks(GATE[j])).ljust(size, '0'))
    # The second symbol of 4201 and the tenth of MARK are both 2.
    # Align their relay commands so the M3 marker always has the same time.
    start = sum(map(len, regular[:9]))-len(clocks(RELAY[4]))
    body = ''.join(regular)+'000000'
    header = ('0'*start+clocks(''.join(RELAY[int(k)] for k in GATE[3]))).ljust(len(body), '0')
    return header, ''.join(conditional)+'000000', body


HEADER, PREFIX, BODY = build()
PERIOD = len(BODY)


@lru_cache(maxsize=10)
def signal(word):
    if word is None:
        return HEADER
    if word == 'prefix':
        return PREFIX
    section = ['0']*192
    for t in pulses(word):
        section[t] = '1'
    return BODY.replace('?'*192, ''.join(section))


@lru_cache(maxsize=10)
def input_times(word):
    return tuple(i for i, c in enumerate(signal(word)) if c == '1')


@lru_cache(maxsize=128)
def block(word, states):
    stream = signal(word)
    ends, shifts, links, peaks = [], [], [], []
    for j, s in enumerate(states):
        end, shift, events, peak = transmit(s, stream)
        ends.append(end)
        shifts.append(shift)
        links.append(events)
        peaks.append(peak)
        if j != 2:
            stream = wire(PERIOD, events)
    return tuple(ends), shifts, links, peaks

SOURCE_BIT = 8905
MID_MARK, MID_BIT = 373, 9111
MARK_TIME, BIT_TIME = 6237, 12374
LIMITS = (3980, 256, 24)


def decode(events):
    """Only marked positions count, independent of the order or initial phases."""
    if not events:
        return None
    if events == (MARK_TIME,):
        return 0
    if events == (MARK_TIME, BIT_TIME):
        return 1
    raise ArithmeticError('Unrecognized output frame')


def layout(n):
    # Multiples of six make a phase swap a literal swap of two horizontal patterns.
    return (0, 3990*(n+4), 4254*(n+4))


def audit():
    def require(ok):
        if not ok:
            raise ArithmeticError('Order certificate failed')

    cases = [(None, c, None, c) for c in range(2)]
    cases += [('prefix', c, None, c) for c in range(2)]
    for a, b, c in product(range(2), repeat=3):
        carry, x = divmod(a+b+c, 2)
        cases.append((digit(a, b), c, x, carry))
    cases += [(FLUSH, c, c, 0) for c in range(2)] + [('', 0, 0, 0)]
    mid_zero = block('', ('2', '2', '2'))[2][1]
    require(MID_MARK in mid_zero and MID_BIT not in mid_zero)
    for word, c, x, carry in cases:
        for p, q in product(range(2), repeat=2):
            start = PHASE[c], RECEIVER[p], RECEIVER[q]
            ends, _, (first, mid, out), peaks = block(word, start)
            require(all(size <= bound for size, bound in zip(peaks, LIMITS)))
            require(len(signal(word)) == PERIOD and ends[0] == PHASE[carry])
            if word is None:
                require(mid == (5560, 6236, 7050, 7621))
                require(ends == start and decode(out) == (None if q else 0))
                continue
            if word == 'prefix':
                y, next_p = (None if p else 0), p
            else:
                require((SOURCE_BIT in first) == bool(x))
                next_p, y = divmod(x+p, 2)
            expected = () if y is None else tuple(sorted(mid_zero+(MID_BIT,)*y))
            require(mid == expected and ends[1] == RECEIVER[next_p])
            next_q, z = (q, None) if y is None else divmod(y+q, 2)
            require(decode(out) == z and ends[2] == RECEIVER[next_q])
    return len(cases)*4


def run(a, b, cin, n, plus, third, capture=False):
    """The program depends only on the operands and width. A switch only sets a phase."""
    words = [None, 'prefix']+[digit((a >> i) & 1, (b >> i) & 1) for i in range(n)]+[FLUSH, '']
    states = PHASE[cin], RECEIVER[int(plus)], RECEIVER[int(third)]
    shifts = [0]*3
    links = [[], [], []]
    inputs, rows = [], []
    bits = [[], [], []]
    count = 0
    for i, word in enumerate(words):
        t = i*PERIOD
        end, drift, events, peaks = block(word, states)
        if any(size > limit for size, limit in zip(peaks, LIMITS)):
            raise ArithmeticError('Block exceeded its space budget')
        if capture:
            inputs.extend(t+u for u in input_times(word))
            for link, stream in zip(links, events):
                link.extend(t+u for u in stream)
        count += len(input_times(word))
        values = (int(SOURCE_BIT in events[0]) if i >= 2 else None,
                  int(MID_BIT in events[1]) if MID_MARK in events[1] else None,
                  decode(events[2]))
        for j, v in enumerate(values):
            if v is not None:
                bits[j].append(str(v))
            shifts[j] += drift[j]
        rows.append(dict(index=i, digits=values, start=states, end=end,
                         marker=t+MARK_TIME, moment=t+BIT_TIME, events=events[2]))
        states = end
    if states != ('2', '2', '2'):
        raise ArithmeticError('Unfinished carry')
    binary = [''.join(reversed(v)) for v in bits]
    values = [int(v, 2) for v in binary]
    data = dict(rows=rows, binary=binary[-1], words=binary, value=values[-1], values=values,
                count=count, duration=PERIOD*len(words), shifts=shifts)
    return data, inputs, links


if __name__ == '__main__':
    print(audit())
    for p, q in product(range(2), repeat=2):
        data = run(3, 2, 0, 3, p, q)[0]
        print(p, q, data['values'], data['count'], data['duration'])
