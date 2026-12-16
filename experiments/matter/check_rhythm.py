"""Independent horizontal control using four bit planes on the whole tape."""
from experiments.matter.check_order import pack, step
from experiments.matter.rhythm import combined, predicted, require
from experiments.matter.inverter import free_m


def horizontal(depth, d, pitch=None, repeats=1):
    pitch = pitch if pitch is not None else 2*d+1
    data = combined(depth, d, pitch, repeats)
    starts = data['starts']
    duration = data['duration']
    base = data['base']
    initial = {x: 1 for x in data['positions']}
    origin = base+duration+1
    separate = pitch >= data['threshold']
    if separate:
        streams, targets = predicted(data, depth, d, pitch)
        require(data['nodes'] == targets and not data['units'])
    final_cut = max([depth*pitch]+[v+4 for v, _ in data['nodes']]+[v+1 for v in data['units']])
    # In a collision, choose a fixed cut beyond every position reached during
    # the unsplit interaction. Width can increase by one per input step.
    if not separate:
        final_cut = max(final_cut, depth*pitch+duration+data['wait']+4)
    end = base+starts[-1]+duration+max((depth+1)*pitch, final_cut)+data['wait']+15
    channels = [depth-1] if not separate else list(range(depth))
    next_u = [0]*depth
    measured = [[] for _ in range(depth)]
    planes = pack(initial, origin, 0)
    for h in range(end):
        for j in channels:
            u = next_u[j]
            if j == depth-1:
                cut = final_cut
            else:
                period = d*7**j
                elapsed = max(0, min(duration, u-base-starts[j]))
                cut = (j+1)*pitch+6*((elapsed+7*period)//(49*period))
            if h != u+cut:
                continue
            if (planes[3] >> (origin+cut)) & 1:
                raise ArithmeticError('Cut crossed a non-binary input')
            if (planes[2] >> (origin+cut)) & 1:
                measured[j].append(u-base)
            next_u[j] += 1
        planes = step(*planes)
    last = {2*(base+t)+1-end:1 for t in data['outputs']}
    last.update({end-2*v:1 for v in data['units']})
    for v, phase in data['nodes']:
        last.update(free_m(phase, v, end, base))
    require(measured[-1] == data['outputs'] and planes == pack(last, origin, end))
    if separate:
        require(measured == streams[1:])
    return end, [len(measured[j]) for j in channels]


if __name__ == '__main__':
    for m, d in ((1,4), (2,4), (2,16), (2,22), (2,28), (3,130), (3,154)):
        print(m, d, horizontal(m,d))
