"""R312/R314. A full adder followed by independently initialized incrementers."""
from collections import Counter
from functools import lru_cache
from itertools import product

from experiments.matter.adder_cost import PHASE, FLUSH, digit, pulses, window
from experiments.matter.increment import CLOCK, CLOCK_AT, transmit
from experiments.matter.inverter import CYCLE

# Symbols 0..5 denote pulse times modulo six. '?' is a single optional pulse.
RELAY = ('4045221434042323421', '530012200521', '121415213153',
         '1045223442143', '503345530213', '32144224310423')
READ = '40?42151'
TRIGGER = (14, 7, 9, 9, 7, 11)


def phases(r):
    return CYCLE[-r % 6], CYCLE[(4-r) % 6]


def expand(symbol, r):
    word = READ if symbol == '?' else RELAY[(int(symbol)-r) % 6]
    return ''.join('?' if c == '?' else str((int(c)+r) % 6) for c in word)


def trigger(symbol, r):
    # Input window number and exact step within it, including delays >= 6.
    if symbol == '?':
        return 4, (3+r) % 6
    k = (int(symbol)-r) % 6
    return TRIGGER[k], 1+((k+r-1) % 6) if k else (6, 8, 4)[r//2]


def audit():
    """Certificate for arbitrary finite depth, including silent gaps."""
    for k, signal in CLOCK.items():
        for s in PHASE:
            if transmit(s, signal)[:3:2] != (s, (CLOCK_AT[k],)) or CLOCK_AT[k] % 6 != k:
                raise ArithmeticError('Invalid source clock')
    for r in (0, 2, 4):
        for symbol in '012345?':
            word = expand(symbol, r)
            j, t = trigger(symbol, r)
            if not (0 < j < len(word)-1 and 0 <= t < 12):
                raise ArithmeticError('Unprotected emission')
            for c, x in product(range(2), range(2) if symbol == '?' else (0,)):
                s = phases(r)[c]
                events = []
                for i, k in enumerate(word):
                    offset = int(k) if k != '?' else (1+r if x else -1)
                    s, _, out, _ = window(s, offset)
                    events.extend((i, y) for y in out)
                    if transmit(s, '000000')[:3] != (s, 0, ()):
                        raise ArithmeticError('Gap changes state')
                carry, bit = (c*x, c ^ x) if symbol == '?' else (c, 1)
                if s != phases(r)[carry] or events != [(j, t)]*bit:
                    raise ArithmeticError((r, symbol, c, x, s, events))
    return dict(relays=36, additions=12)


def sizes(n, depth):
    """Count without materializing the exponentially long input. Depth excludes M1."""
    if type(n) is not int or n < 1 or type(depth) is not int or depth < 1:
        raise ValueError('Positive width and number of receivers required')
    blocks = (2**(n+1)-1+depth).bit_length()
    counts = Counter('?')
    for i in reversed(range(depth)):
        new = Counter()
        for symbol, amount in counts.items():
            for k in expand(symbol, 2*i % 6):
                new[k] += amount
        counts = new
    support = sum(counts.values())-1
    clocks = sum(counts[str(k)]*w.count('1') for k, w in CLOCK.items())
    return dict(blocks=blocks, support=support, clocks=clocks,
                count=blocks*clocks+16*n+9, period=48*support+192+6)


@lru_cache(maxsize=4)
def schedule(depth):
    """Compile the support backwards, then locate every possible pulse forwards."""
    if not 1 <= depth <= 4:
        raise ValueError('Use sizes() for larger depths')
    layers = ['?']
    for i in reversed(range(depth)):
        layers.append(''.join(expand(k, 2*i % 6) for k in layers[-1]))
    source = layers.pop()
    left, right = source.split('?')
    before = ''.join(CLOCK[int(k)] for k in left)
    after = ''.join(CLOCK[int(k)] for k in right)+'000000'
    times, t = [], 0
    for k in source:
        times.append(t+(73 if k == '?' else CLOCK_AT[int(k)]))
        t += 192 if k == '?' else 48
    marks = []
    for i, word in enumerate([source, *reversed(layers)]):
        if len(times) != len(word):
            raise ArithmeticError('Timing mismatch')
        blocks = [v-v%6 for v in times]
        if blocks[-1]+12 > t+6 or any(b-a < 12 for a, b in zip(blocks, blocks[1:])):
            raise ArithmeticError('Overlapping windows')
        marks.append((times[word.index('?')], tuple(v for v, k in zip(times, word) if k != '?')))
        if i == depth:
            break
        r = 2*i % 6
        times, pos = [], 0
        for symbol in layers[-1-i]:
            j, delay = trigger(symbol, r)
            times.append(blocks[pos+j]+delay)
            pos += len(expand(symbol, r))
    return before, after, tuple(marks)


@lru_cache(maxsize=64)
def source_signal(word, depth):
    before, after, _ = schedule(depth)
    section = ['0']*192
    for t in pulses(word):
        section[t] = '1'
    return before+''.join(section)+after


@lru_cache(maxsize=64)
def wire(duration, events):
    signal = ['0']*duration
    for t in events:
        signal[t] = '1'
    return ''.join(signal)


@lru_cache(maxsize=24)
def source_events(word, depth):
    return tuple(i for i, bit in enumerate(source_signal(word, depth)) if bit == '1')


def run(a, b, cin, n, choices):
    """Simulate every stage on its predecessor's actual full output."""
    depth = len(choices)
    _, _, marks = schedule(depth)
    cost = sizes(n, depth)
    codes = [PHASE]+[phases(2*i % 6) for i in range(depth)]
    states = [p[c] for p, c in zip(codes, (cin, *choices))]
    shifts = [0]*len(states)
    spans = [0]*len(states)
    links = [[] for _ in states]
    inputs, rows = [], []
    for i in range(cost['blocks']):
        word = digit((a >> i) & 1, (b >> i) & 1) if i < n else FLUSH if i == n else ''
        signal = source_signal(word, depth)
        base = cost['period']*i
        inputs.extend(base+t for t in source_events(word, depth))
        row = []
        for j, (time, fixed) in enumerate(marks):
            start = states[j]
            end, shift, out, peak = transmit(start, signal)
            if end not in codes[j] or tuple(t for t in out if t != time) != fixed:
                raise ArithmeticError('Unexpected pulse or residual form')
            spans[j] = max(spans[j], shifts[j]+peak)
            shifts[j] += shift
            states[j] = end
            links[j].extend(base+t for t in out)
            row.append(dict(bit=int(time in out), moment=base+time, start=start, end=end,
                            incoming=codes[j].index(start), carry=codes[j].index(end)))
            if j < depth:
                signal = wire(len(signal), out)
        rows.append(row)
    if len(inputs) != cost['count'] or states != [p[0] for p in codes]:
        raise ArithmeticError('Incomplete program')
    bits = [''.join(str(row[j]['bit']) for row in reversed(rows)) for j in range(depth+1)]
    return dict(**cost, rows=rows, binary=bits[-1], values=[int(s, 2) for s in bits],
                duration=cost['period']*len(rows), spans=spans, shifts=shifts, links=list(map(len, links))), inputs, links


def triple(a, b, cin, width, plus, third):
    data = run(a, b, cin, width, (plus, third))[0]
    data['value'] = data['values'][-1]
    for i, (src, mid, last) in enumerate(data['rows']):
        data['rows'][i] = dict(index=i, a=(a >> i) & 1, b=(b >> i) & 1,
                               middle=src['bit'], second=mid['bit'], bit=last['bit'],
                               moment=last['moment'], stages=[src, mid, last])
    return data


if __name__ == '__main__':
    print(audit())
    for d in range(1, 7):
        print(d, sizes(3, d))
