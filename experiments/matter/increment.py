"""R309. Drive a second M with the full, unfiltered output of a serial adder."""
from functools import lru_cache
from itertools import product

from experiments.matter.adder_cost import PHASE, FLUSH, digit, pulses
from experiments.matter.inverter import CYCLE, sweep

# Each binary string is an input waveform for M1, not a list of offsets.
# Both carry phases survive it. The one emission is timed for M2.
CLOCK = {
    0: '001011001000010100101110100010011100110110101110',
    1: '000001011001000010100010010001000001010001001010',
    2: '001110010010000101001011101000100111001111000000',
    3: '000010010000101000100100010000010100010010110100',
    4: '000010010000010000100011010010010010000100011110',
    5: '000001110010010000101001011101000100111001111000',
}
CLOCK_AT = {0: 36, 1: 43, 2: 38, 3: 39, 4: 40, 5: 41}
RECEIVER = ('2', '2121')
SPAN = 115  # maximum occupied width including drift within one block
DURATION = 528
DATA = 169
RESULT = 375
SUPPORT = (40, 84, 328, 374, 427, 473, 523)


@lru_cache(maxsize=8)
def program(word):
    section = ['0']*192
    for t in pulses(word):
        section[t] = '1'
    return CLOCK[4] + CLOCK[0] + ''.join(section) + ''.join(CLOCK[i] for i in (4, 2, 1, 5, 1))


@lru_cache(maxsize=128)
def transmit(shape, signal):
    """Run every diagonal. Cache only entire identical local experiments."""
    shift, peak, out = 0, len(shape), []
    for t, bit in enumerate(signal):
        shape, y = sweep(shape, int(bit))
        peak = max(peak, shift+len(shape))
        trimmed = shape.lstrip('0')
        shift += len(shape)-len(trimmed)
        shape = trimmed
        if y:
            out.append(t)
    return shape, shift, tuple(out), peak


@lru_cache(maxsize=16)
def waveform(events):
    bits = ['0']*DURATION
    for t in events:
        bits[t] = '1'
    return ''.join(bits)


def audit():
    def require(ok):
        if not ok:
            raise ArithmeticError('Invalid two-M certificate')

    for k, signal in CLOCK.items():
        for s in PHASE:
            end, _, out, _ = transmit(s, signal)
            require(len(signal) == 48 and end == s and out == (CLOCK_AT[k],))
    for a, b, c in product(range(2), repeat=3):
        value = a+b+c
        check_source(digit(a, b), c, value % 2, value//2, require)
    for c in range(2):
        check_source(FLUSH, c, c, 0, require)
    check_source('', 0, 0, 0, require)
    for x, c in product(range(2), repeat=2):
        events = SUPPORT + (DATA,)*x
        end, _, out, _ = transmit(RECEIVER[c], waveform(events))
        require(end == RECEIVER[x*c] and out == (RESULT,)*((x+c) % 2))
    for s in CYCLE:
        require(transmit(s, '0'*6)[:3] == (s, 0, ()))
    return dict(clock=2*len(CLOCK), source=11, receiver=4)


def check_source(word, cin, bit, carry, require):
    signal = program(word)
    end, shift, out, peak = transmit(PHASE[cin], signal)
    require(len(signal) == DURATION and end == PHASE[carry])
    require(out == tuple(sorted(SUPPORT+(DATA,)*bit)))
    require(peak <= SPAN and signal.count('1') == 121+len(word))


def run(a, b, cin, width, increment=True):
    first, second = PHASE[cin], RECEIVER[int(increment)]
    rows, inputs, link, output = [], [], [], []
    pos1 = pos2 = 0
    for i in range(width+2):
        base = DURATION*i
        x, y = (a >> i) & 1, (b >> i) & 1
        word = digit(x, y) if i < width else FLUSH if i == width else ''
        signal = program(word)
        incoming, extra = PHASE.index(first), RECEIVER.index(second)
        first, d1, events, peak = transmit(first, signal)
        if pos1+peak >= SPAN*(width+2)+6:
            raise ArithmeticError('Insufficient separation')
        second, d2, out, _ = transmit(second, waveform(events))
        pos1 += d1
        pos2 += d2
        if first not in PHASE or second not in RECEIVER or out not in ((), (RESULT,)):
            raise ArithmeticError('Unexpected receiver or source response')
        inputs.extend(base+j for j, v in enumerate(signal) if v == '1')
        link.extend(base+j for j in events)
        output.extend(base+j for j in out)
        rows.append(dict(index=i, a=x, b=y, incoming=incoming, carry=PHASE.index(first),
                         middle=int(DATA in events), extra=extra, nextExtra=RECEIVER.index(second),
                         bit=int(bool(out)), moment=base+RESULT, dataTime=base+DATA,
                         support=[base+j for j in events if j != DATA], shift=pos1, shift2=pos2))
    binary = ''.join(str(r['bit']) for r in reversed(rows))
    total = ''.join(str(r['middle']) for r in reversed(rows))
    return dict(rows=rows, binary=binary, value=int(binary, 2), intermediate=int(total, 2),
                duration=DURATION*len(rows), count=len(inputs), distance=SPAN*len(rows)+6,
                linkCount=len(link)), inputs, link, output


if __name__ == '__main__':
    print(audit())
