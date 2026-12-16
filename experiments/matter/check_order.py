"""R316 control: horizontal half-steps on the whole tape with four bit planes."""
from experiments.matter.adder_order import run, layout, PHASE, RECEIVER
from experiments.matter.inverter import CYCLE
from experiments.matter.inverter import free_m


def pack(row, origin, h):
    # At h the pair numbered v occupies h-2v and h-2v+1.
    planes = [0]*4
    for x, value in row.items():
        side = (x-h) & 1
        planes[2*side+value-1] |= 1 << (origin+(h-x+side)//2)
    return tuple(planes)


def step(a, b, c, d):
    # a,b are the left input's 1 and 2 masks. c,d are the right input's.
    # Outputs on the left move to the next pair v+1 as its right input.
    empty_left, empty_right = ~(a|b), ~(c|d)
    both = (a & d) | (b & empty_right)
    return ((empty_left & d) | (a & empty_right), (a & c) | both,
            ((empty_left & c) | (b & d)) << 1, both << 1)


def check(a, b, cin, n, plus, third):
    data, inputs, links = run(a, b, cin, n, plus, third, capture=True)
    pos = layout(n)
    base = 6
    row = {2*(base+t)+1: 1 for t in inputs}
    for v, s in zip(pos, (PHASE[cin], RECEIVER[plus], RECEIVER[third])):
        row.update(free_m(CYCLE.index(s), v))
    origin = data['duration']+base
    epoch = origin
    end = epoch+pos[-1]+24*(n+4)+32
    planes = pack(row, origin, 0)
    cuts = (*pos[1:], pos[-1]+24*(n+4)+6)
    streams = [[], [], []]
    for h in range(end):
        for v, stream in zip(cuts, streams):
            u = h-v-base
            if u >= 0:
                if (planes[3] >> (origin+v)) & 1:
                    raise ArithmeticError('Non-binary link')
                if (planes[2] >> (origin+v)) & 1:
                    stream.append(u)
        planes = step(*planes)
    if streams != links:
        raise ArithmeticError('Link mismatch')
    expected = {2*(base+t)+1-end: 1 for t in links[-1]}
    for v, delta in zip(pos, data['shifts']):
        expected.update(free_m(0, v+delta, end, epoch))
    if planes != pack(expected, origin, end):
        raise ArithmeticError('Unexpected final tape')
    return data['values'], list(map(len, streams)), streams[-1], end


if __name__ == '__main__':
    for p in (1, 0):
        print(check(3, 2, 0, 3, p, 1-p), flush=True)
