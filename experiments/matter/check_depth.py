"""Direct R312 control. Only the original horizontal pair rule updates the tape."""
from experiments.matter.adder_depth import run, phases, PHASE
from experiments.matter.inverter import CYCLE, frames
from experiments.matter.inverter import free_m


def check(a, b, cin, n, choices):
    data, inputs, links = run(a, b, cin, n, choices)
    blocks = n+2
    pos = (0, 1500*blocks, 1600*blocks)
    origin, base = 2*pos[-1]+12, 6
    codes = (PHASE, phases(0), phases(2))
    row = {2*(base+t)+1: 1 for t in inputs}
    for v, code, c in zip(pos, codes, (cin, *choices)):
        row.update(free_m(CYCLE.index(code[c]), v))
    seed = ''.join(str(row.get(x, 0)) for x in range(-origin, max(row)+1))
    epoch = base+data['duration']
    end = epoch+pos[-1]+14*blocks+32
    streams = [[], []]
    for h, frame in enumerate(frames(seed, end)):
        for stream, v in zip(streams, pos[1:]):
            t = h-v-base
            if t >= 0 and frame.get(origin+h-2*v+1):
                if frame[origin+h-2*v+1] != 1:
                    raise ArithmeticError('Non-binary link')
                stream.append(t)
    if streams != links[:2]:
        raise ArithmeticError('Link mismatch')
    total = a+b+cin+sum(choices)
    output = [5334*i+3305 for i in range(blocks) if (total >> i) & 1]
    expected = {2*(base+t)+1-end: 1 for t in output}
    for v, code, shift in zip(pos, codes, data['shifts']):
        expected.update(free_m(CYCLE.index(code[0]), v+shift, end, epoch))
    if {x-origin: value for x, value in frame.items()} != expected:
        raise ArithmeticError('Final frame mismatch')
    return data['values'], list(map(len, streams)), output, end


if __name__ == '__main__':
    print(check(7, 7, 1, 3, (1, 1)), flush=True)
    print(check(7, 7, 1, 3, (1, 0)), flush=True)
