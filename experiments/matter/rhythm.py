"""R338–343. Regular input, equal-spacing starters and successive division by seven."""
from experiments.matter.formation import classify, settle
from experiments.matter.inverter import CYCLE, sweep
from experiments.matter.m_counter import growth_certificate

# If the first pulse sees phase p, the only output in seven intervals
# appears after DELAY[p] complete intervals plus one more diagonal.
DELAY = (None, 4, 6, 2, 1, 5)


def require(ok):
    if not ok:
        raise ArithmeticError('Regular-drive certificate failed')


def interval(s, d, pulse=True):
    """Return all events, next state and the maximum occupied width."""
    events = []
    peak = len(s)
    for i in range(d):
        s, y = sweep(s, int(pulse and i == 0))
        if y:
            events.append(i)
        peak = max(peak, len(s))
    return s, events, peak


def orbit(phase, d):
    """One finite certificate per residue, with exact temporal translation."""
    if d >= 12 and d%6 == 0 and phase == 4:
        return 'growth'
    s = CYCLE[phase]
    seen = {}
    events = []
    t = drift = 0
    while s and s not in seen:
        seen[s] = (t, drift)
        s, out, _ = interval(s, d)
        events.extend(t*d+i for i in out)
        # For a large representative, an extra six blank steps must preserve
        # the entire state and emit nothing, at every reachable interval.
        if d >= 13:
            require(interval(s, 6, False)[:2] == (s, []))
        drift += len(s)-len(s.lstrip('0'))
        s = s.lstrip('0')
        t += 1
        require(t <= 12)
    if not s:
        require(not events)
        return 'empty', t
    first, pos = seen[s]
    require(all(i >= first*d for i in events))
    return 'cycle', first, t-first, drift-pos, [i-first*d for i in events]


def audit():
    growth_certificate()
    for d in range(1, 19):
        for p in range(6):
            r = orbit(p, d)
            if d%6 == 4 and p:
                require(r == ('cycle', 0, 7, 6, [DELAY[p]*d+1]))
            elif d%6 == 3 and d >= 9 and p in (1, 2, 4):
                t = (3 if p == 4 else 4)*d+5
                require(r == ('cycle', 2 if p==1 else 0, 5, 3, [t, t+1]))
            else:
                require(r == 'growth' or r[0] == 'empty' or not r[-1])

    # The phase-3 cycle, including enough room for every silent extension.
    s = '202'
    before = ['202', '002121', '00012202', '000221', '00002202', '0000021', '0000001']
    for i, shape in enumerate(before):
        require(s == shape)
        s, out, peak = interval(s, 4)
        require(out == ([1] if i == 2 else []))
        extension, events, extra = interval(s, 6, False)
        require((extension, events) == (s, []))
        require(max(peak, extra) <= (9 if i < 6 else 10))
    require(s == '000000202')
    # One aligned pitch below the separation threshold. The last pulse
    # sees a free unit and a phase-2 M three positions farther away.
    require(interval('100221', 7)[:2] == ('2', [4,5,6]))

    s = '2020000002'
    for _ in range(10):
        s, out, _ = interval(s, 4)
        require(not out)
    require(s == '0'*9+'2211')
    require(interval('2211', 4)[:2] == ('02211', []))
    require(settle('2211') == (4, '20002', ([(0, 0), (4, 0)], []), []))
    return dict(cases=108, phases=5, spacing=4, drift=6)


def threshold(depth, repeats=1):
    """Least aligned pitch for all final groups to retain distinct free blocks."""
    return 9 if depth == 1 else 36*repeats*7**(depth-2)+9


def schedule(depth, d, pitch, repeats=1):
    """Positions at h=0 and relative output times in the independent regime."""
    if depth < 1 or repeats < 1 or d < 4 or d%6 != 4 or pitch < 9 or pitch%6 != 3:
        raise ValueError('Expected positive depth and repeats, d = 4 mod 6, B = 3 mod 6')
    n = 7**depth*repeats
    k = (pitch-1)//2
    inputs = list(range(0, d*n, d))
    starts = [0]
    for j in range(depth):
        starts.append(starts[-1]+2*7**j*d+1)
    positions = [pitch*i for i in range(2-2*depth, 2)]
    positions.extend(pitch+2*d*i for i in range(1, n+1))
    return dict(positions=positions, base=k+d, starts=starts, inputs=inputs, size=n,
                threshold=threshold(depth, repeats), duration=n*d)


def combined(depth, d, pitch, repeats=1):
    """Run the unsplit chain for every actual input, including contact."""
    plan = schedule(depth, d, pitch, repeats)
    # First right-moving states at u = base. The other starters are ahead
    # by j*pitch in local u, hence their phases alternate between 3 and 0.
    s = ''.join(CYCLE[(3+j*pitch)%6].ljust(pitch, '0') for j in range(depth)).rstrip('0')
    out = []
    for t in plan['inputs']:
        s, events, _ = interval(s, d)
        out.extend(t+i for i in events)
    wait, _, (m, units), late = settle(s)
    out.extend(plan['duration']+i for i in late)
    # Back-project each free phase to relative time zero.
    nodes = [(v, (p-wait-plan['duration']) % 6) for v, p in m]
    plan.update(nodes=nodes, units=units, outputs=out, wait=wait)
    return plan


def predicted(plan, depth, d, pitch):
    streams = [list(range(start, start+plan['duration'], d*7**j))
               for j, start in enumerate(plan['starts'])]
    nodes = [(j*pitch+6*(plan['size']//7**(j+1)),
              (3-plan['starts'][j]-plan['duration'])%6) for j in range(depth)]
    return streams, nodes


def experiment(depth=2, d=22, repeats=1):
    if (type(depth) is not int or depth not in (1, 2, 3)
            or type(d) is not int or d not in range(4, 161, 6)
            or type(repeats) is not int or repeats not in (1, 2, 3)):
        raise ValueError('Выберите 1–3 пары и серии, шаг d от 4 до 160 через 6.')
    pitch = 2*d+1
    data = combined(depth, d, pitch, repeats)
    streams, expected = predicted(data, depth, d, pitch)
    separate = pitch >= data['threshold']
    if separate:
        require(data['outputs'] == streams[-1] and data['nodes'] == expected and not data['units'])
    data.update(separate=separate, streams=streams if separate else [], pitch=pitch,
                expected=streams[-1])
    return data


def uniform_audit():
    """R342. A complete block freezes the state in both dense cases."""
    for gap, n, state, first in [(1, 4, '22', 4), (3, 3, '00210212', 8)]:
        tile = ('1'+'0'*(gap-1))*2
        for k in (n-1, n, n+1):
            d = classify(tile*k)
            if k >= n:
                require(d['state'] == state)
            count = k-3 if gap == 1 else 3*(k-1)
            require(d['escaped'] == list(range(first, first+count)))
            require(len(d['molecules']) == 1 and not d['units'])
    return True


if __name__ == '__main__':
    print(audit(), uniform_audit())
    for m in (1, 2, 3):
        data = experiment(m, (threshold(m)-1)//2)
        print(m, data['pitch'], list(map(len, data['streams'])), data['nodes'])
