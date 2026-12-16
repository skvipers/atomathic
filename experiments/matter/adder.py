"""R302–305. A full adder per M, with one pulse train for all digits."""
from itertools import product

from experiments.matter import increment
from experiments.matter import adder_depth
from experiments.matter import adder_order
from experiments.matter import mixed_chain
from experiments.matter import program_equivalence
from experiments.matter.inverter import CYCLE
from experiments.matter.adder_cost import (A, B, END, SLOT, FORWARD, pulses, window, packed_groups,
                        packed_word, command_slots as packed_slots, serial)


def groups(n):
    """Number of non-carry input slots for n bit positions."""
    return 12*((6**n-1)//5)


def reference(remaining, packed=False):
    """Displacement of the zero code, including transmission of higher bits."""
    if packed:
        return 11 + 2*packed_groups(remaining) + 2*remaining
    return 11 + 3*groups(remaining)


def layout(width, packed=False):
    pos = 0
    for i in range(width):
        yield pos
        pos += reference(width-1-i, packed)+12


def encode(a, b, cin, width):
    """Encode the operands independently. No sums or carries are compiled."""
    word = ''
    for i in reversed(range(width)):
        above = ''.join(FORWARD[int(c)] for c in word)
        word = A[(a >> i) & 1] + B[(b >> i) & 1] + END + above
    return ('0' if cin else '-') + word


def command_slots(i, packed=False):
    if packed:
        return packed_slots(i)
    return [3*6**i-2 + k*6**i for k in range(12)]


def carry_time(i, packed=False):
    # Numbering of the common command slots, independent of the input data.
    return SLOT*command_slots(i, packed)[8] + i+1 + (4*(i+1)) % 6


def propagate(initial, events, span):
    """Sparse simulation on absolute diagonals. Skip only exact silent cycles."""
    s = initial
    position = 0
    peak = len(s)
    result = []
    last = -1
    for time in events:
        j, offset = divmod(time, SLOT)
        if j <= last or j >= span:
            raise ArithmeticError('Unexpected pulse outside slot schedule')
        if j > last+1:
            same, shift, out, size = window(s, -1)
            if same != s or shift or out:
                raise ArithmeticError('Cannot skip an active interval')
            peak = max(peak, position+size)
        s, shift, out, size = window(s, offset)
        peak = max(peak, position+size)
        position += shift
        result.extend(SLOT*j+t for t in out)
        last = j
    if s not in CYCLE:
        raise ArithmeticError('M did not return to its free cycle')
    return s, position, result, peak


def run(a, b, cin, width, cut=None, packed=False):
    """Each M receives the actual emissions from the previous one."""
    word = (packed_word if packed else encode)(a, b, cin, width)
    events = pulses(word)
    start = events
    rows = []
    links = []
    for i, base in enumerate(layout(width, packed)):
        # Local slot j at stage i starts at absolute time SLOT*j+i.
        incoming = [t-i for t in events]
        shape, shift, out, peak = propagate(CYCLE[(1+2*i) % 6], incoming, len(word))
        zero = reference(width-i-1, packed)
        if peak >= zero+12 or shift not in (zero-1, zero):
            raise ArithmeticError('Unexpected displacement or contact between stages')
        if shape != CYCLE[(5+2*i) % 6]:
            raise ArithmeticError('Unexpected final phase')
        emitted = [t+i for t in out]
        links.append(emitted)
        moment = carry_time(i, packed)
        carry = int(moment in emitted)
        # The detector sits at a fixed coordinate. It sees 2 for one, 0 for zero.
        detector = zero-1
        digit = int(('0'*shift + shape)[detector] == '2')
        local_slots = command_slots(i, packed)
        active = set(local_slots)
        command = [t for t in events if (t-i)//SLOT in active]
        rows.append(dict(index=i, a=(a >> i) & 1, b=(b >> i) & 1,
                         incoming=int((carry_time(i-1, packed) if i else 0) in events),
                         carry=carry, moment=moment, bit=digit, shift=shift,
                         zero=zero, base=base, command=command, count=len(emitted)))
        events = [t for t in emitted if t != moment] if cut == i else emitted
    if len(events) > 1 or (events and events[0] != carry_time(width-1, packed)):
        raise ArithmeticError('Unexpected final output')
    binary = str(int(bool(events))) + ''.join(str(r['bit']) for r in reversed(rows))
    return dict(binary=binary, value=int(binary, 2), rows=rows, slots=len(word),
                duration=SLOT*len(word)+width-1, count=len(start)), start, links


def experiment(a=7, b=1, cin=0, width=3, cut=None, mode='classic', plus=True, third=True,
               program='+*+**+', target=None, other=None):
    timed = mode in ('serial', 'pair', 'triple', 'order', 'mixed', 'compare')
    if (not (timed or mode in ('classic', 'packed'))
            or type(plus) is not bool or type(third) is not bool
            or type(width) is not int or not 1 <= width <= (32 if timed else 5)
            or any(type(x) is not int or not 0 <= x < 2**width for x in (a, b))
            or type(cin) is not int or cin not in (0, 1)
            or cut is not None and (timed or type(cut) is not int or not 0 <= cut < width-1)):
        raise ValueError('Проверьте ширину, слагаемые и номер отключённого переноса.')
    if mode == 'compare':
        return program_equivalence.compare(a, b, cin, width, program, other)
    if mode == 'mixed':
        data = mixed_chain.experiment(a, b, cin, width, program, target)
        data['shortest'] = program_equivalence.shortest(data['program'])
        data['functions'] = program_equivalence.function_count(len(data['program']))
        return data
    if mode == 'order':
        return adder_order.run(a, b, cin, width, plus, third)[0]
    if mode == 'triple':
        return adder_depth.triple(a, b, cin, width, plus, third)
    if mode == 'pair':
        return increment.run(a, b, cin, width, plus)[0]
    data = (serial(a, b, cin, width) if mode == 'serial'
            else run(a, b, cin, width, cut, mode == 'packed'))[0]
    data['costs'] = [str(groups(width)+cin), str(packed_groups(width)+cin), str(16*width+9)]
    return data


def verify():
    """Finite induction certificate for arbitrary width, using integer checks."""
    cases = relays = 0
    for phase in range(3):
        def check(initial, word, expected_shift, outgoing):
            start = CYCLE[(initial+2*phase) % 6]
            end = CYCLE[(5+2*phase) % 6]
            s, pos, signals, peak = start, 0, [], 0
            for j, c in enumerate(word):
                s, shift, out, size = window(s, -1 if c == '-' else int(c))
                peak = max(peak, pos+size)
                pos += shift
                signals.extend(SLOT*j+t for t in out)
                # Gaps grow at every layer. Check that arbitrarily many empty
                # slots can be inserted between any two inputs of the block.
                same, drift, extra, size = window(s, -1)
                if same != s or drift or extra:
                    raise ArithmeticError('Unstable gap')
                peak = max(peak, pos+size)
            if (s, pos, signals) != (end, expected_shift, outgoing) or peak > expected_shift+10:
                raise ArithmeticError('Invalid stage certificate')

        for a, b, c in product(range(2), repeat=3):
            word = encode(a, b, c, 1)
            local = ''.join('-' if x == '-' else str((int(x)+4*phase) % 6) for x in word)
            carry = [9*SLOT+(4+4*phase) % 6+1] if a+b+c >= 2 else []
            check(1, local, 11-(a+b+c) % 2, carry)
            cases += 1
        for r, word in enumerate(FORWARD):
            local = ''.join(str((int(x)+4*phase) % 6) for x in word)
            check(5, local, 3, [3*SLOT+1+(r+4*(phase+1)) % 6])
            relays += 1
    return dict(additions=cases, relays=relays)


if __name__ == '__main__':
    print(verify())
    for n in range(1, 6):
        result = experiment((1 << n)-1, 1, 0, n)
        print(n, result['binary'], result['slots'], result['count'])
