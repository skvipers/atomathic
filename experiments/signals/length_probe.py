"""R345, R351, R358, R368. Length from the last pulse, using a fixed binary probe."""
from functools import lru_cache

from experiments.matter.formation import BLOCKS, settle
from experiments.matter.inverter import sweep
from experiments.matter.m_counter import A, EVEN_MINUS, PLUS, block, division_certificate, value
from experiments.matter.mass_bound import shortest

# All times count u from the start of the command, beginning with 0.
PROBE = '01101110000010000010000101001000100001100101000100011'
FEWER = '01111010000100100010000001100000000010000010000010000100011'
LIGHT = '10000101000010000010000010000101000010000010000010000010000100011'
MARK = '221002210'
AFTER = '210002100'
FIRST_MARK = '2020200002100'
FIRST_AFTER = '2210220202000'
FIRST_CORE = ('0110010010010010001000101100001000010010001000000000000110001000'
              '0010000101000010000100100010000001100010011')
FIRST = PLUS*4+FIRST_CORE
FAST = ('01100100100100100010001011000010000100100010000000000001100010000'
        '010000101000010000101000001100010010000010001011')
FAST_SMALL = {1: 25, 2: 43, 3: 77, 4: 104, 5: 116}
LAGS = (0, 2, 1)
SMALL = {1: 52, 2: 32, 3: 53}


def _check(ok):
    if not ok:
        raise ArithmeticError('Length probe certificate failed')


def measure(m, command=PROBE, marker='', capture=False):
    """Simulate all steps, including the silent tail. m is the physical M count."""
    if type(m) is not int or m < 1:
        raise ValueError('The chain must contain at least one group')
    state = (A*m+marker).rstrip('0')
    rows = [state] if capture else []
    output = []
    for i, b in enumerate(command):
        state, y = sweep(state, int(b))
        if y:
            output.append(i)
        if capture:
            rows.append(state)
    t, free, (nodes, units), late = settle(state)
    if capture:
        for i in range(t):
            state, _ = sweep(state, 0)
            rows.append(state)
        _check(state == free)
    output.extend(len(command)+i for i in late)
    return dict(response=output, rows=rows, inputs=[i for i, c in enumerate(command) if c == '1'],
                final=free, molecules=nodes, units=units, end=len(command)+t)


def last(m, marked=False):
    if not marked and m < 4:
        return SMALL[m]
    q, r = divmod(m-(1 if marked else 4), 3)
    return (10 if marked else 58)+6*q+LAGS[r]


def decode(t, marked=False):
    """Only the final outgoing timestamp, no access to the chain."""
    if not marked and t in SMALL.values():
        return next(m for m in SMALL if SMALL[m] == t)
    q, lag = divmod(t-(10 if marked else 58), 6)
    if q < 0 or lag not in LAGS:
        raise ValueError('Unexpected pulse timestamp')
    return (1 if marked else 4)+3*q+LAGS.index(lag)


def decode_first(t):
    """First pulse for FIRST_MARK. This observation does not need a stop rule."""
    for r, start in enumerate((15, 17, 14)):
        if t >= start and (t-start) % 6 == 0:
            return 3*((t-start)//6)+r+1
    raise ValueError('Unexpected pulse timestamp')


def decode_direct(t):
    """Direct first-pulse experiment. The dense chain has no built-in marker."""
    return decode_first(t-(len(FIRST)-5))


def decode_fast(t):
    if t in FAST_SMALL.values():
        return next(m for m in FAST_SMALL if FAST_SMALL[m] == t)
    return 5+decode_first(t-(len(FAST)-5))


def decode_fewer(t):
    if t in (37, 59):
        return 1 if t == 37 else 2
    q, lag = divmod(t-64, 6)
    if q < 0 or lag not in LAGS:
        raise ValueError('Unexpected pulse timestamp')
    return 3+3*q+LAGS.index(lag)


def decode_light(t):
    if t in (64, 65):
        return t-63
    q, lag = divmod(t-70, 6)
    if q < 0 or lag not in LAGS:
        raise ValueError('Unexpected pulse timestamp')
    return 3+3*q+LAGS.index(lag)


# First m following the uniform law, then three possible offsets per group.
# An independent reader sees only the timestamp, the synchronized start and
# the selected experiment. It does not get the final state or the true m.
READERS = {
    'last': (PROBE, '', False, decode, 4, (58, 60, 59)),
    'fewer': (FEWER, '', False, decode_fewer, 3, (64, 66, 65)),
    'light': (LIGHT, '', False, decode_light, 3, (70, 72, 71)),
    'first': (FAST, '', True, decode_fast, 6, (123, 125, 122)),
    'uniform_first': (FIRST, '', True, decode_direct, 1, (189, 191, 188)),
    'last_mark': ('00011', MARK, False, lambda t: decode(t, True), 1, (10, 12, 11)),
    'first_mark': ('00011', FIRST_MARK, True, decode_first, 1, (15, 17, 14)),
}


def timestamp(mode, m):
    """Predicted time for the relevant endpoint, including short exceptions."""
    if type(m) is not int or m < 1:
        raise ValueError('Expected positive M count')
    *_, start, offsets = READERS[mode]
    if m < start:
        return {'last': SMALL, 'first': FAST_SMALL, 'fewer': {1: 37, 2: 59},
                'light': {1: 64, 2: 65}}[mode][m]
    q, r = divmod(m-start, 3)
    return offsets[r]+6*q


def observe(mode, events):
    """Consume only as many output digits as needed. Times start at zero."""
    cmd, marker, first, decoder, start, offsets = READERS[mode]
    stamp = stop = None
    for i, out in enumerate(events):
        if out:
            stamp = i
            if stop is None:
                if first:
                    stop = i
                elif not marker and i <= len(cmd):
                    stop = len(cmd)
                else:
                    stop = i+2
        if i == stop:
            return dict(decoded=decoder(stamp), stamp=stamp, known=i, first=first,
                        start=start, offsets=offsets)
    raise ValueError('Incomplete output stream')


def marker_certificate():
    division_certificate()
    z = '0'*5
    _check(block(MARK, z) == (AFTER, z))
    _check(block(AFTER, z+'0') == (AFTER, z+'0'))
    # The first M of this row can be preceded by any number of zeros.
    _check(block('0200'+'2020'*3, '0'*6) == ('0200'+'0'*8+'0200', '0'*6))
    for r, trace in enumerate(([5], [5, 6, 7], [5, 6])):
        _, _, _, out = settle('0200'+'2020'*r+AFTER)
        _check(out == trace)
    _check(block(FIRST_MARK, z) == (FIRST_AFTER, z))
    _check(block(FIRST_AFTER, z+'0') == (FIRST_AFTER, z+'0'))
    for r, trace in enumerate(([10, 11], [12, 13], [9])):
        _check(settle('0200'+'2020'*r+FIRST_AFTER)[-1] == trace)
        _check(decode_first(5+trace[0]) == r+1)
    return True


def certify(command=PROBE, start=4, exceptional=None, tail_word=AFTER, fixed=None,
            *, first=False):
    """A fixed point of the temporal history through one additional A suffices."""
    marker_certificate()
    if exceptional is None:
        exceptional = SMALL
    width = len(command)
    if fixed is None:
        fixed = start+2
    h = command
    head = ''
    # Before start: use exact finite examples. After start: two neighbouring
    # normal forms and a stationary block certify the induction step.
    for m in range(1, fixed+1):
        before = h
        tile, h = block(A, h)
        head += tile
        tail, out = block('0'*(width+1), h)
        state = (head+tail).strip('0')
        _check('2' not in out)
        if m < start:
            _, _, _, late = settle(state)
            events = [i for i, b in enumerate(out) if b == '1']+[width+i for i in late]
            _check(events and events[0 if first else -1] == exceptional[m])
        else:
            _check(not out.strip('0'))
            _check(state == ('200'+'2020'*(m-start)+tail_word).rstrip('0'))
            if m == fixed:
                # The intervening block is a rotation of 2020. Inserting a
                # repeat at this exact boundary keeps the phase of the suffix.
                _check(before == h)
                left = len(head)-len(head.lstrip('0'))
                cut = len(head)-left-4
                _check(3 <= cut <= 3+4*(m-1-start))
                _check(tile == ('2020'*2)[(cut-3)%4:(cut-3)%4+4])
    _check(len(set(exceptional.values())) == start-1)
    _check(max(exceptional.values(), default=-1) < width+5)
    return dict(length=width, pulses=command.count('1'), start=start, fixed=h)


def audit():
    return dict(last=certify(), fewer=certify(FEWER, 3, {1: 37, 2: 59}),
                light=certify(LIGHT, 3, {1: 64, 2: 65}),
                first=certify(FIRST, 1, {}, FIRST_AFTER, 8),
                fast=certify(FAST, 6, FAST_SMALL, FIRST_AFTER, first=True))


def free_words(width):
    if width == 0:
        yield ''
    for tile in ('0', '1', *BLOCKS):
        if len(tile) <= width:
            for tail in free_words(width-len(tile)):
                yield tile+tail


def minimum_marker(width=9, first=False):
    """Full tile widths. A free M occupies all four slots of its cycle."""
    hits = []
    for n in range(width+1):
        for word in free_words(n):
            final = []
            for r in range(3):
                events = settle('0200'+'2020'*r+word)[-1]
                if not events:
                    break
                final.append(events[0 if first else -1] % 6)
            if len(set(final)) == 3:
                hits.append(word)
    return hits


def marked_seed(m, first=False):
    """Binary horizontal seed before reading. Return the epoch u ≡ 4 mod 6."""
    if type(m) is not int or m < 1:
        raise ValueError('Expected positive M count')
    if first:
        k = (1-4*m) % 6
        sites = [0, 3, 10, 17, 18, 23, 8*m+18, 8*m+19+2*k]
        sites.extend(28+8*i for i in range(m-1))
    else:
        k = (-4*m) % 6 or 6
        sites = [0, 3, 10, 15, 8*m+10, 8*m+11+2*k]+[20+8*i for i in range(m-1)]
    seed = ['0']*(max(sites)+1)
    for x in sites:
        seed[x] = '1'
    return ''.join(seed), 10*m+(8 if first else 4)+k


def horizontal(m, marked=False, capacity=None, *, first=False, word=None):
    """Use one common absolute interrogation time for all 1 ≤ m ≤ capacity."""
    if capacity is None:
        capacity = m
    if type(capacity) is not int or not 1 <= m <= capacity:
        raise ValueError('Invalid capacity')
    if marked or first:
        if word is not None:
            raise ValueError('A marked chain uses the two-pulse command')
        seed = marked_seed(m, first)[0]
        epoch = marked_seed(capacity, first)[1]
        word = '00011'
    else:
        seed = shortest(m).rjust(12*capacity+12, '0')
        epoch = 18*capacity+6
        if word is None:
            word = PROBE
        if not isinstance(word, str) or set(word)-set('01'):
            raise ValueError('Expected a binary command')
    row = list(seed.ljust(2*(epoch+len(word)), '0'))
    for i, b in enumerate(word):
        row[2*(epoch+i)+1] = b
    return ''.join(row), epoch


@lru_cache(maxsize=1)
def bulk():
    """Each input to a homogeneous run reaches a spatial fixed point quickly."""
    queue = [A]
    transitions = {}
    for tile in queue:
        for c in '012':
            y, prefix = c, ''
            for step in range(3):
                w, z = block(tile, y)
                if z == y:
                    break
                prefix += w
                y = z
            else:
                raise ArithmeticError('The homogeneous run did not stabilize')
            transitions[tile, c] = prefix, w, y
            if w not in queue:
                queue.append(w)
    _check(set(queue) == {(t+t)[i:i+4] for t in BLOCKS for i in range(4)})
    return transitions


def threshold(steps):
    """Uniform sufficient chain size for equality of all outputs in [0,steps)."""
    vals = {A: 0}
    transitions = bulk()
    for _ in range(steps):
        new = {}
        for tile, used in vals.items():
            for c in '012':
                prefix, nxt, _ = transitions[tile, c]
                new[nxt] = max(new.get(nxt, 0), used+len(prefix)//4)
        vals = new
    return max(vals.values())


def rebuild(m):
    """Adaptive read and restoration. Only boundary pulses control the commands."""
    if type(m) is not int or m < 1:
        raise ValueError('Expected positive M count')
    state, n = A*m, 0
    inputs, responses = [], []
    t = 0

    def send(word):
        nonlocal state, t
        start = t
        for b in word:
            if b == '1':
                inputs.append(t)
            state, y = sweep(state, int(b))
            if y:
                responses.append(t)
            t += 1
        return bool(responses and responses[-1] >= start)

    while send(EVEN_MINUS):
        n += 1
    for _ in range(n):
        _check(not send(PLUS))
    _check(value(state) == n)
    return dict(count=n+1, inputs=inputs, outputs=responses, final=state, steps=t)


if __name__ == '__main__':
    print(certify(), minimum_marker())
    print(len(bulk()), threshold(53))
    for m in range(1, 13):
        print(m, measure(m)['response'], measure(m, '00011', MARK)['response'])
