"""R273, R276. Compile turns into one data-independent series at the entrance."""
from functools import lru_cache

from experiments.matter import inverter
from experiments.matter import junction

# Phases at the beginning of the incoming B,A,C slots.
PHASE = {'+': '21', '-': '202', '=': '2202'}
DELAY = {'+': 13, '-': 17, '=': 15}
RESET_FIRST = (12, 24, 26, 27, 27, 26, 22, 23)
RESET = (22, 25, 27, 26, 27, 27, 26)

# Index by requested output delay modulo six from the preceding input.
# Gaps between input pulses may be extended by multiples of six.
EMIT = {
    '21': ((10,14,13,10), (10,12,10,10), (15,10), (13,15,10), (10,13,10), (14,10,10)),
    '2121': ((10,15,10), (13,13,10), (11,10,10), (10,14,10,10), (11,11,13,10), (12,10)),
}


def pad(minimum, residue):
    return minimum + (residue-minimum) % 6


def lift(last, targets, minimum):
    """Construct a sparse preimage of the next stage's common pulses."""
    state = '21'
    for target in targets:
        gaps = [pad(minimum,g) for g in EMIT[state][(target-last) % 6]]
        gaps[0] += target-last-1-sum(gaps)
        if gaps[0] < minimum:
            raise ValueError('Insufficient separation for this construction')
        for gap in gaps:
            last += gap
            yield last
        state = '2121'


def compile_chain(turns):
    """Return slot spacing, local output origins and common inputs per stage."""
    minima = [10]
    for _ in turns:
        minima.append(4*(minima[-1]+5)+1)
    spacing = pad(minima[-1],4)
    origins = [22]
    clocks = [list(junction.SUPPORT)]
    for i,turn in enumerate(turns):
        # The old source sends at spacing four. Later turns use spacing d.
        incoming = spacing if i else 4
        guard = 11*(minima[i]+5)+1 if i else 300
        first = 2*incoming + pad(guard,DELAY[turn])
        pulses = [first] + [first+spacing+4+k*spacing for k in range(5)]
        clocks.append(pulses)
        origins.append(pulses[3]+1)

    for i in reversed(range(len(turns))):
        clock = clocks[i]
        last = clock[-1] if i else 30
        for g in (RESET if i else RESET_FIRST):
            last += pad(minima[i],g)
            clock.append(last)
        targets = (origins[i]+t for t in clocks[i+1])
        clock.extend(lift(last, targets, minima[i]))
    return spacing, origins, clocks


@lru_cache(maxsize=16384)
def interval(state, length):
    """One pulse, then zeros. Retain displacement separately from the shape."""
    peak = len(state)
    outputs = []
    for j in range(length):
        state,b = inverter.sweep(state, int(j==0))
        peak = max(peak,len(state))
        if b:
            outputs.append(j)
    if length>=10:
        check = state
        for _ in range(6):
            check,bit = inverter.sweep(check,0)
            peak = max(peak,len(check))
            if bit:
                raise ArithmeticError('Unexpected late emission')
        if check!=state:
            raise ArithmeticError('Unverified silent interval')
    shape = state.lstrip('0')
    if not shape:
        raise ArithmeticError('Lost travelling state')
    return shape, len(state)-len(shape), peak, tuple(outputs)


def propagate(phase, pulses):
    """Accelerate only exact silent cycles. All output events come from sweep."""
    state = inverter.feed(phase,(),pulses[0] % 6)[0]
    events = []
    offset, width = 0, 4
    for i,t in enumerate(pulses):
        gap = pulses[i+1]-t if i+1<len(pulses) else 12
        if gap<1:
            raise ValueError('Pulses must be strictly increasing')
        steps = gap if gap<10 else 10+(gap-10)%6
        state,shift,peak,out = interval(state,steps)
        width = max(width,offset+peak)
        offset += shift
        events.extend(t+j for j in out)
    return events, state, offset, width


def trial(turns, plan, port, hit):
    spacing, origins, clocks = plan
    incoming = sorted(set(clocks[0]) | junction.packet(port, hit))
    results = []
    start = 0
    for i,origin in enumerate(origins):
        phase = PHASE[turns[i-1]] if i else '202'
        events,shape,shift,width = propagate(phase,incoming)
        d = spacing if i else 4
        slots = [origin+d, origin, origin+2*d]
        signal = [t for t in events if t<=origin+2*d]
        decoded = junction.decode(signal,slots)
        tail = [t-origin for t in events if t>origin+2*d]
        expected = clocks[i+1] if i+1<len(clocks) else []
        if (signal and decoded is None) or tail!=expected or shape not in inverter.CYCLE:
            raise ArithmeticError('Unexpected pulse or residual')
        results.append(dict(start=start,phase=phase,slots=[start+t for t in slots],
                            received=decoded,clock=len(tail),width=width,shift=shift,
                            residue=shape,events=[start+t for t in events]))
        # Pass actual emissions, including the clock, never a reconstructed message.
        incoming = [t-origin for t in events]
        start += origin
    return results


def layout(turns):
    """Choose one arrangement for all eight inputs, independent of message and marker."""
    plan = compile_chain(turns)
    trials = {(p,h):trial(turns,plan,p,h) for p in (0,1,2,None) for h in (False,True)}
    v = [0]
    for i,turn in enumerate(turns):
        width = max(rows[i]['width'] for rows in trials.values())
        start = trials[0,False][i+1]['start']
        required = inverter.CYCLE.index(PHASE[turn])-3-start
        v.append(pad(v[-1]+max(108,width+6),required))
    return plan, trials, v


def physical(turns, port, hit):
    """Independent open-tape run. Measure horizontal cells on a cut after each M."""
    (_,_,clocks),trials,v = layout(turns)
    root = 2*v[-1]
    occupied = {root-2*x+j for x in v for j in (0,9)}
    inputs = set(clocks[0]) | junction.packet(port,hit)
    occupied.update(root+29+2*t for t in inputs)
    seed = ''.join('1' if x in occupied else '0' for x in range(max(occupied)+1))
    cuts = [x+max(rows[i]['width'] for rows in trials.values())+2 for i,x in enumerate(v)]
    end = 14+max(inputs)+cuts[-1]+32
    events = [[] for _ in v]
    for h,row in enumerate(inverter.frames(seed,end)):
        for i,cut in enumerate(cuts):
            t = h-14-cut
            x = h+root-2*cut+1
            if t>=0 and row.get(x,0):
                events[i].append(t)
    return events


def experiment(turns='+++', port=0, hit=False):
    if (not isinstance(turns,str) or not 1<=len(turns)<=7 or any(c not in PHASE for c in turns)
            or (port is not None and (type(port)!=int or port not in range(3))) or type(hit)!=bool):
        raise ValueError('Проверьте порт, метку и последовательность поворотов.')
    (d,_,clocks),trials,v = layout(turns)
    rows = trials[port,hit]
    results = []
    for i,row in enumerate(rows):
        results.append({k:val for k,val in row.items() if k!='events'} |
                       dict(distance=2*(v[i]-v[i-1]) if i else 0))
    return dict(rows=results,spacing=d,common=len(clocks[0]),last=clocks[0][-1],
                extent=2*v[-1]+30+2*clocks[0][-1],
                checks=[dict(port=p,hit=h,path=[r['received'] for r in run])
                        for (p,h),run in trials.items()])


if __name__ == '__main__':
    for n in range(1,8):
        result = experiment('+'*n)
        print(n+1, result['common'], result['extent'], result['checks'][0]['path'])
