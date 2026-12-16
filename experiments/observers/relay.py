"""R78–R80. Two triples share the ordinary scattering rule, with controls."""
from functools import lru_cache
import json

from experiments.paths import TRIALS
from experiments.observers import observer_cover
from experiments.observers import packet_clock as packet

DATA = TRIALS / 'relay_trials.json'
A = ((1, 0),)*3
B = {27: ((6, 2), (22, 17), (20, 18)), 9: ((8, 6), (0, 1), (4, 5))}
CUT = {27: 30, 9: 78}
END = {27: 66, 9: 20484}
SKIP = {27: 4, 9: 78}


def network(size):
    # The first nine vertices make a smaller recursive triangle. Close its two ports.
    if size not in B:
        raise ValueError("Expected 9 or 27 vertices")
    return tuple(tuple(u for u in row if u < size)
                 for row in observer_cover.network(9)[:size])


def run(ports, start, steps, *, cut=None, skip=None):
    """Emit the moving edge, its destination and whether another group changed it.
    Fixed slots 0..2 are A and 3..5 are B. No group check in the native turn.
    """
    state = list(start)
    for t in range(1, steps+1):
        i = (t-1) % 6
        u, v = state[i]
        own = other = False
        for j, (_, w) in enumerate(state):
            if j != i and w == v:
                if i//3 == j//3:
                    own = True
                else:
                    other = True
        coupled = (cut is None or t <= cut) and t != skip
        hit = own or (other and coupled)
        w = packet.turn(ports, u, v, hit)
        changed = other and not own and len(ports[v]) > 2
        state[i] = (v, w)
        yield t, i, u, v, w, hit, changed


def snapshot(ports, start, steps, **mode):
    if steps % 6:
        raise ValueError("Use a complete turn of all six slots")
    result = list(start)
    for _, i, _, v, w, _, _ in run(ports, start, steps, **mode):
        result[i] = (v, w)
    return tuple(result)


def isolated(ports, group):
    """Exhaust an isolated orbit. First tick is indexed from 1, like a move."""
    markers = packet.packets(ports)
    ticks = []
    for t, q in enumerate(packet.cycle(ports, group), 1):
        if q in markers:
            u, v = q[0]
            ticks.append([t, v, packet.turn(ports, u, v, True)])
    return dict(period=t, ticks=ticks)


def trains(ports, start, steps, **mode):
    """Physical runs, including threes straddling a change of group or cycle seam."""
    prev = None
    length = 0
    ticks = []
    for t, i, u, v, w, hit, _ in run(ports, start, steps+2, **mode):
        length = length+1 if prev == (v, w) else 1
        prev = v, w
        if length >= 3 and len(ports[v]) == 2:
            tag = {2: "A", 5: "B"}.get(i, "AB")
            ticks.append([t-2, tag, v, w])
    return ticks


def first_return(ports, start, limit):
    """Forget A/B, measure the first return in moving queue order."""
    q = start
    for t, i, u, v, w, _, _ in run(ports, start, limit):
        q = q[1:]+((v, w),)
        if q == start:
            return t
    return None


def reader(ports, start, period):
    """Shortest cyclic suffix distinguishing the second exit at node 1."""
    events = [(t, str(int(hit))) for t, _, _, v, _, hit, _ in run(ports, start, period)
              if v == 0]
    word = "".join(bit for _, bit in events)
    target = next(i for i, (t, _) in enumerate(events) if t == 2)
    previous = []
    for k in range(1, len(word)+1):
        windows = packet.windows(word, k)
        matches = [events[i][0] for i, w in enumerate(windows) if w == windows[target]]
        if matches == [2]:
            return dict(pattern=windows[target], previous=previous, count=len(word),
                        history=word[1-k:])
        previous = matches
    raise ValueError("No unique local suffix on this orbit")


def study(size):
    ports, start = network(size), A+B[size]
    cut, end = CUT[size], END[size]
    contacts = [t for t, *_, changed in run(ports, start, cut) if changed]
    cases = {}
    for key, mode in [("together", {}), ("apart", dict(cut=0)),
                      ("skip", dict(skip=SKIP[size])), ("split", dict(cut=cut))]:
        cases[key] = dict(ticks=trains(ports, start, end-2, **mode), **mode)
    after = snapshot(ports, start, cut)
    # Hold the observation time fixed and remove one effective contact at a time.
    tests = []
    for t in contacts:
        changed = snapshot(ports, start, cut, skip=t)
        tests.append(dict(skip=t, b=isolated(ports, changed[3:])))
    variants = []
    for alt in packet.changes(ports, A):
        altered = alt+B[size]
        ticks = trains(ports, altered, end-2)
        variants.append(dict(source=alt, b_ticks=[r[0] for r in ticks if r[1] == "B"]))
    result = dict(size=size, ports=ports, start=start, end=end, contacts=contacts, cases=cases,
                  source=isolated(ports, A), control=isolated(ports, B[size]),
                  cut=cut, after=after, free=isolated(ports, after[3:]),
                  remove_one=tests, variants=variants)
    if size == 9:
        result["return"] = first_return(ports, start, 40962)
        result["full_ticks"] = trains(ports, start, 40962)
        result["reader"] = reader(ports, start, result["return"])
    else:
        # A continuing interaction need not reproduce the isolated receiver's interval.
        result["continued_ticks"] = trains(ports, start, 150000)
        result["first_only"] = isolated(ports, snapshot(ports, start, 6, cut=4)[3:])
    return result


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    DATA.write_text(json.dumps([study(n) for n in (27, 9)], indent=2)+"\n", encoding="utf-8")
