"""R320, R322–324. Numeric equivalence, shortest chains and timed output."""
from bisect import bisect_left
from functools import lru_cache

from experiments.matter.mixed_chain import Tape, decode, distinct, run


def signature(program):
    """The represented map on arbitrary S is scale*S + bias."""
    scale, bias = 1, 0
    for op in program:
        if op == '+':
            bias += 1
        elif op == '*':
            scale *= 2
            bias *= 2
        else:
            raise ValueError('Expected + or *')
    return scale, bias


def shortest(program):
    scale, bias = signature(program)
    high, low = divmod(bias, scale)
    # Strip the sentinel leading bit. Keep every leading zero in the low part.
    return '+'*high+''.join('*+' if b == '1' else '*' for b in bin(scale+low)[3:])


def function_count(depth):
    """Number of distinct functions at exactly this depth, including identity at 0."""
    return distinct(depth+3)-4-depth*(depth+3)//2


@lru_cache(maxsize=32)
def header_bounds(depth):
    # No operand, receiver phases or original program needed for the schedule.
    tape = Tape()
    bounds = [0]
    for gate in range(depth, 0, -1):
        key = tape.frame(depth, gate, '')
        bounds.append(bounds[-1]+tape.nodes[key][1])
    return tuple(bounds)


def recover(depth, events):
    """Read from a complete, synchronized stream, with its first time at u=0."""
    bounds = header_bounds(depth)
    if any(t < 0 for t in events) or any(t >= u for t, u in zip(events, events[1:])):
        raise ValueError('Invalid event times')
    reverse = []
    left = 0
    for start, stop in zip(bounds, bounds[1:]):
        right = bisect_left(events, stop, left)
        bit = decode([t-start for t in events[left:right]])
        reverse.append('+' if bit is None else '*')
        left = right
    return ''.join(reversed(reverse))


def measure(a, b, cin, width, program):
    result = run(a, b, cin, width, program)
    times = [int(t) for row in result['rows'] for t in row['events']]
    recovered = recover(len(program), times)
    scale, bias = signature(program)
    if recovered != program or int(result['values'][-1]) != scale*(a+b+cin)+bias:
        raise ArithmeticError('Program or value mismatch')
    return dict(program=program, values=result['values'], count=result['count'],
                duration=result['duration'], scale=scale, bias=bias,
                first=str(times[0]) if times else None, recovered=recovered,
                marks=''.join('1' if op == '*' else '0' for op in reversed(recovered)),
                shortest=shortest(program))


def compare(a, b, cin, width, program, other):
    if any(type(w) is not str or len(w) > 16 or set(w)-set('+*') for w in (program, other)):
        raise ValueError('Каждая цепочка допускает до 16 операций +1 и ×2.')
    left, right = [measure(a, b, cin, width, w) for w in (program, other)]
    return dict(left=left, right=right, equal=signature(program) == signature(other))
