"""Direct R317 controls for all eight three-receiver programs."""
from itertools import product

from experiments.matter.adder_cost import PHASE
from experiments.matter.increment import RECEIVER, transmit
from experiments.matter.mixed_chain import Tape, frames, decode
from experiments.matter.check_order import pack, step
from experiments.matter.inverter import free_m
from experiments.matter.formation import starter


def check():
    source = None
    for ops in product('+*', repeat=3):
        name = ''.join(ops)
        tape = Tape()
        cursors = [0]
        streams = [[] for _ in range(5)]
        shifts = [0]*4
        for _, keys, _, _, drift, _, _, _ in frames(1, 1, 1, 1, name, tape):
            for link, key in zip(streams, keys):
                link.extend(tape.times(key, cursors[-1]))
            cursors.append(cursors[-1]+tape.nodes[keys[0]][1])
            shifts = [a+b for a, b in zip(shifts, drift)]
        if source is None:
            source = streams[0]
        if source != streams[0]:
            raise ArithmeticError('Different source')
        # Materialize the input. Pass the actual emitted pulses to each next M.
        states = [PHASE[1]]+[RECEIVER[int(op == '+')] for op in ops]
        events = source
        for state, shift, expected in zip(states, shifts, streams[1:]):
            signal = ['0']*cursors[-1]
            for t in events:
                signal[t] = '1'
            end, drift, events, _ = transmit(state, ''.join(signal))
            if end != '2' or drift != shift or list(events) != expected:
                raise ArithmeticError('Stream or residue mismatch')
        value = 3
        for op in ops:
            value = value+1 if op == '+' else value*2
        bits = [decode([t-start for t in events if start <= t < stop])
                for start, stop in zip(cursors, cursors[1:])]
        if int(''.join(str(b) for b in reversed(bits) if b is not None), 2) != value:
            raise ArithmeticError('Arithmetic mismatch')
        print(name, value, len(source), cursors[-1], flush=True)


def horizontal(program, assemble=False):
    """Whole horizontal tape, both orders with exactly the same spacing."""
    tape = Tape()
    pos = (0, 16200, 17400)
    streams = [[] for _ in range(4)]
    shifts = [0]*3
    duration = 0
    for _, keys, _, _, drift, peaks, _, _ in frames(1, 1, 1, 1, program, tape):
        for i, size in enumerate(peaks):
            if shifts[i]+size >= (16200, 1200, 120)[i]:
                raise ArithmeticError('Insufficient separation')
            shifts[i] += drift[i]
        for stream, key in zip(streams, keys):
            stream.extend(tape.times(key, duration))
        duration += tape.nodes[keys[0]][1]
    base = 12 if assemble else 6
    origin = duration+base
    end = origin+pos[-1]+150
    row = {2*(base+t)+1: 1 for t in streams[0]}
    for v, phase in zip(pos, [3]+[4 if op == '+' else 0 for op in program]):
        if assemble:
            row.update({x: 1 for x in starter(v, phase)})
        else:
            row.update(free_m(phase, v))
    if assemble and (set(row.values()) != {1} or any(x+1 in row for x in row)):
        raise ArithmeticError('Expected separated units')
    planes = pack(row, origin, 0)
    measured = [[], [], []]
    cuts = (*pos[1:], pos[-1]+120)
    for h in range(end):
        for v, link in zip(cuts, measured):
            u = h-v-base
            if u >= 0:
                if (planes[3] >> (origin+v)) & 1:
                    raise ArithmeticError('Unexpected 2')
                if (planes[2] >> (origin+v)) & 1:
                    link.append(u)
        planes = step(*planes)
    expected = {2*(base+t)+1-end: 1 for t in streams[-1]}
    for v, delta in zip(pos, shifts):
        expected.update(free_m(0, v+delta, end, origin))
    if measured != streams[1:] or planes != pack(expected, origin, end):
        raise ArithmeticError('Horizontal mismatch')
    print(program, end, 'half-steps', 'assembled' if assemble else 'prepared', flush=True)


if __name__ == '__main__':
    check()
    horizontal('+*')
    horizontal('*+')
    horizontal('+*', assemble=True)
    horizontal('*+', assemble=True)
