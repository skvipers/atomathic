"""R70–R74. Natural corner packets and passive finite detectors on the queue."""
from collections import Counter
from functools import lru_cache
from itertools import permutations, product
import json

from experiments.paths import TRIALS
from experiments.observers import horizon
from experiments.observers import observer_cover

DATA = TRIALS / 'packet_trials.json'
PATTERN = "100011"


def turn(ports, u, v, hit):
    row = ports[v]
    return row[(row.index(u)+(-1 if hit else 1)) % len(row)]


def forward(ports, q):
    (u, v), a, b = q
    w = turn(ports, u, v, v in (a[1], b[1]))
    return a, b, (v, w)


def backward(ports, q):
    a, b, (v, w) = q
    u = turn(ports, w, v, v not in (a[1], b[1]))
    return (u, v), a, b


def rotate(v, n):
    # Cycle the three child labels at every level, including leading zeroes.
    place, out = 1, 0
    while place < n:
        out += ((v//place+1) % 3)*place
        place *= 3
    return out


def packets(ports):
    """Eligible states before the first transfer. Sign + keeps a lone successor local."""
    result = {}
    for v, row in enumerate(ports):
        if len(row) == 2:
            for u in row:
                w = turn(ports, u, v, True)
                inside = turn(ports, v, w, False) in row
                result[((u, v),)*3] = 1 if inside else -1
    return result


def detect(word, pattern):
    """Mealy machine. State is the longest proper prefix that is also a suffix."""
    transitions = {}
    for state in range(len(pattern)):
        for bit in "01":
            suffix = pattern[:state]+bit
            nxt = max(j for j in range(len(pattern)) if suffix.endswith(pattern[:j]))
            transitions[state, bit] = nxt, suffix == pattern
    state = 0
    for bit in word:
        state, hit = transitions[state, bit]
        yield state, hit


def cycle(ports, q):
    first = q
    while True:
        yield q
        q = forward(ports, q)
        if q == first:
            return


def windows(word, k):
    expanded = word[-(k-1):]+word if k > 1 else word
    return [expanded[i:i+k] for i in range(len(word))]


def analyze(ports, start):
    times = [[] for _ in ports]
    hits = [[] for _ in ports]
    eligible = packets(ports)
    marks = []
    for t, q in enumerate(cycle(ports, tuple(start)), 1):
        (u, v), a, b = q
        times[v].append(t)
        hits[v].append(str(int(v in (a[1], b[1]))))
        if q in eligible:
            marks.append(dict(move=t, source=u, corner=v, destination=turn(ports, u, v, True),
                              direction=eligible[q]))
    words = ["".join(w) for w in hits]
    # Control: a fixed node with only the original binary stream.
    fixed = words[1]
    fixed_ticks = [times[1][i] for i, (_, tick) in enumerate(
                   list(detect(fixed[-6:]+fixed, "1000011"))[6:]) if tick]
    corners = [v for v, row in enumerate(ports) if len(row) == 2]
    machine_ticks = []
    for v in corners:
        word = words[v]
        # Prime with five old bits so that the cycle seam is treated like any other cut.
        trace = list(detect(word[-5:]+word, PATTERN))[5:]
        machine_ticks.extend(times[v][i] for i, (_, tick) in enumerate(trace) if tick)
    physical = [(m["move"] % t)+1 for m in marks if m["direction"] == 1]
    if sorted(machine_ticks) != sorted(physical):
        raise AssertionError((machine_ticks, physical))
    shortest = []
    for length in range(1, len(PATTERN)+1):
        counts = Counter(w for v in corners for w in windows(words[v], length))
        if any(c == 1 for c in counts.values()):
            shortest = sorted(w for w, c in counts.items() if c == 1)
            break
    # Shortest suffix distinguishing the second exit of this specific packet.
    target, = [m for m in marks if m["direction"] == 1]
    v = target["corner"]
    i = times[v].index(physical[0])
    suffix_counts = []
    for k in range(1, len(PATTERN)+1):
        suffix = windows(words[v], k)[i]
        suffix_counts.append(sum(windows(words[other], k).count(suffix) for other in corners))
    return dict(period=t, marks=marks, machine=machine_ticks, node2=fixed_ticks, shortest=shortest,
                suffix_counts=suffix_counts, corner_word=windows(words[v], 6)[i])


def changes(ports, q):
    for i, (u, v) in enumerate(q):
        for other in ports[v]:
            if other != u:
                yield q[:i]+((other, v),)+q[i+1:]


def separated(ports, marked, period):
    corners = [v for v, row in enumerate(ports) if len(row) == 2]
    starts = []
    for order in permutations(corners):
        for incoming in product(*(ports[v] for v in order)):
            q = tuple(zip(incoming, order))
            if q in marked:
                v, phase = marked[q]
                starts.append(dict(start=list(map(list, q)), corner=v, delay=(-phase) % period))
    return sorted(starts, key=lambda x: x["delay"])


def census(ports):
    """Exhaust all queues, including repeated directed edges. Audit the inverse."""
    edges = [(u, v) for v, row in enumerate(ports) for u in row]
    eligible = packets(ports)
    marked, seen = {}, set()
    periods = []
    for start in product(edges, repeat=3):
        if start in seen:
            continue
        q, marks, length = start, [], 0
        while q not in seen:
            seen.add(q)
            if eligible.get(q) == 1:
                marks.append(q)
            new = forward(ports, q)
            if backward(ports, new) != q:
                raise AssertionError(q)
            q = new
            length += 1
        if q != start:
            raise AssertionError("Transient into an earlier orbit")
        periods.append(length)
        if marks:
            if len(marks) != 1:
                raise AssertionError("Expected fixed-corner orbits for size 27")
            for phase, state in enumerate(cycle(ports, marks[0])):
                marked[state] = (marks[0][0][1], phase)
    example = ((1, 0),)*3
    period = period_of(ports, example)
    perturbations = []
    for state in changes(ports, example):
        if state in marked:
            delay = -marked[state][1] % period
        else:
            delay = None
        perturbations.append(dict(period=period_of(ports, state), delay=delay))
    return dict(states=len(seen), cycles=len(periods), marked_states=len(marked),
                separated=separated(ports, marked, period),
                marked_cycles=len({v for v, _ in marked.values()}), perturbations=perturbations)


def period_of(ports, start):
    return sum(1 for _ in cycle(ports, start))


def survey(size, sign):
    """O(number of edges) space. Advance between each pair of successive packet events."""
    ports = observer_cover.network(size//3)
    if len(ports) != size:
        raise ValueError("Expected a network size of 27 times a power of three")
    eligible = packets(ports)
    edges = [(u, v) for v, row in enumerate(ports) for u in row]
    index = {x: i for i, x in enumerate(edges)}
    vtx = [v for u, v in edges]
    solo = [index[v, turn(ports, u, v, False)] for u, v in edges]
    meet = [index[v, turn(ports, u, v, True)] for u, v in edges]
    markers = {index[q[0]] for q, d in eligible.items() if d == sign}
    first, = [i for i in markers if vtx[i] == 0]
    a = b = c = first
    events, step = [], 0
    corners = {v: bytearray() for v, row in enumerate(ports) if len(row) == 2}
    # Keep only local words, not the global trajectory.
    corner_log = [corners.get(v) for v in vtx]
    while True:
        if a == b == c and a in markers:
            if step and a == first:
                break
            u, v = edges[a]
            events.append(dict(step=step, source=u, corner=v, destination=vtx[meet[a]],
                               local_index=len(corners[v])))
        v = vtx[a]
        hit = v == vtx[b] or v == vtx[c]
        if corner_log[a] is not None:
            corner_log[a].append(48+hit)
        nxt = meet[a] if hit else solo[a]
        a, b, c = b, c, nxt
        step += 1
    if len(events) not in (1, 3) or [e["step"] for e in events] != list(range(0, step, step//len(events))):
        raise AssertionError((size, sign, events))
    pattern = PATTERN.encode()
    # The word has no proper border of length >1. Count overlaps as well.
    matches = 0
    for log in corners.values():
        extended = log[-5:]+log
        i = extended.find(pattern)
        while i >= 0:
            matches += 1
            i = extended.find(pattern, i+1)
    for event in events:
        log = corners[event["corner"]]
        i = event["local_index"]+1
        event["word"] = "".join(chr(log[j % len(log)]) for j in range(i-5, i+1))
    return dict(size=size, direction=sign, period=step, gap=step//len(events),
                matches=matches, events=events)


def trials():
    ports, starts = horizon.corner()
    return dict(orbits=[analyze(ports, s) for s in starts], census=census(ports),
                sizes=[survey(n, sign) for n in (27, 81, 243) for sign in (1, -1)])


def clip(ports, source, corner):
    q = ((source, corner),)*3
    for _ in range(6):
        q = backward(ports, q)
    frames = []
    for _ in range(19):  # 18 visible moves, plus the state after the last one
        frames.append(q)
        q = forward(ports, q)
    return frames


@lru_cache(maxsize=1)
def example():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    data["ports"] = observer_cover.network(9)
    data["edges"] = {}
    for row in data["sizes"]:
        ports = observer_cover.network(row["size"]//3)
        data["edges"][str(row["size"])] = [(v, w) for v, neighbors in enumerate(ports)
                                         for w in neighbors if v < w]
        for e in row["events"]:
            e["frames"] = clip(ports, e["source"], e["corner"])
    return data


if __name__ == "__main__":
    DATA.write_text(json.dumps(trials(), indent=2)+"\n", encoding="utf-8")
