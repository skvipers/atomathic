"""R133–136. The exiting probe switches one bit of the next word."""
from collections import Counter, defaultdict
from functools import lru_cache
from math import lcm
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.observers import packet_clock
from experiments.logic import replay
from experiments.logic import wake

DATA = TRIALS / 'rewrite_trials.json'
STRIDE = 42
RELEASE = (25, 15, 5)
PAIRS = tuple(product(replay.WORDS, repeat=2))


def network():
    g, starts = replay.loop(stride=STRIDE, detour=6)
    install_writes(g, starts, RELEASE, 1)
    return g, starts


def install_writes(g, starts, releases, offset):
    # The waiting word moves down three separate return lines. Each crosses
    # its probe's last four stations once for each possible release time.
    for k, lane in enumerate(('A', 'b', 'c')):
        split, join = f'W{k}.{offset-1}', f'X{k}'
        for release in releases:
            at = int(starts[1][k][0][1].split('.')[1])+release+offset
            for b in (0, 1):
                prefix = f"{lane}{b}."
                before, after = prefix+str(at-1), prefix+str(at+4)
                for pos in range(at, at+4):
                    del g[prefix+str(pos)]
                g[before][1], g[after][0] = split, join
                key = f"{k}.{release}."
                solo, hit, other = key+'s'+str(b), key+'h'+str(b), key+'h'+str(1-b)
                for path in (solo, hit):
                    replay.wire(g, split, [path+'a', path+'b'], join)
                g[split].extend([hit+'a', before, solo+'a'])
                g[join].extend([solo+'b', after, other+'b'])


def prediction(words):
    """High-level reference, never consulted by the physical simulation."""
    current, following = words
    k = replay.value(current)
    bits = list(following)
    bits[k] = str(1-int(bits[k]))
    return ''.join(bits), current


def run(graph, state, rounds=STRIDE, *, block=False, reverse=False):
    """Only queue, port order and occupancy drive the forward and inverse turns."""
    q = list(state)
    nodes = [v for _, v in state]
    outputs, contacts = [], []
    order = range(len(q)-1, -1, -1) if reverse else range(len(q))
    for t in range(1, rounds+1):
        for j in order:
            u, v = q[j]
            if reverse:
                u, v = v, u
            nodes[j] = None
            hit = v in nodes
            if hit and (v.startswith('W') and v.endswith('.0') or v.startswith('X')):
                contacts.append((t, j, v))
                if block:
                    hit = False
            w = packet_clock.turn(graph, u, v, hit != reverse)
            if w.startswith('O'):
                outputs.append((t, j, w))
            q[j] = (w, v) if reverse else (v, w)
            nodes[j] = q[j][1]
    return q, outputs, contacts


def encode(starts, pair, phases, odd=False):
    state = replay.initial(starts, pair, phases)
    if odd:
        state[:6] = state[3:6]+state[:3]
    return state


def reduce_word(word):
    return ''.join(str(int(bit != word[0])) for bit in word[1:])


def reduced_step(pair):
    active, waiting = pair
    k = active.count('1')
    return f"{int(waiting, 2) ^ (3, 2, 1)[k]:02b}", active


def orbit(start, step):
    path = []
    state = start
    while state not in path:
        path.append(state)
        state = step(state)
    if state != start:
        raise ValueError("Non-periodic initial state")
    return path


def cycles(states, step):
    used = set()
    result = []
    for state in states:
        if state not in used:
            path = orbit(state, step)
            used.update(path)
            result.append(path)
    return result


def observer():
    paths = {pair: orbit(pair, prediction) for pair in PAIRS}
    rows, dist = [], Counter()
    for pair, path in paths.items():
        half = len(path)//2
        complement = tuple(f"{7-int(w, 2):03b}" for w in pair)
        if path[half] != complement:
            raise ValueError("Missing simultaneous inversion")
        dist[len(path)] += 1
        stream = ''.join(str(replay.value(x)) for x, _ in path)
        rows.append(dict(words=pair, period=len(path), outputs=stream[:half]))
    # Compare histories starting at every possible word boundary, including wraps.
    windows = []
    for n in range(1, 7):
        groups = defaultdict(list)
        for row in rows:
            text = row['outputs']*2
            groups[text[:n]].append((row['words'], text[n]))
        ambiguous = {key: sorted({y for _, y in pairs}) for key, pairs in groups.items()
                     if len({y for _, y in pairs}) > 1}
        windows.append(dict(width=n, histories=len(groups), ambiguous=ambiguous))
    reduced = cycles(product(('00', '01', '10', '11'), repeat=2), reduced_step)
    if ambiguous or len(groups) != 16 or any(len(v) != 4 for v in groups.values()):
        raise ValueError("Unexpected observer ambiguity")
    return dict(rows=rows, periods=dict(dist), reduced=reduced, windows=windows,
                common_period=lcm(*dist),
                forecast={key: entries[0][1] for key, entries in groups.items()})


def study():
    graph, starts = network()
    checked = changed = 0
    for pair, phases, odd in product(PAIRS, wake.PHASES, (False, True)):
        q = encode(starts, pair, phases, odd)
        end, out, hits = run(graph, q)
        target = prediction(pair)
        k = replay.value(pair[0])
        t = RELEASE[phases[k]]
        slot = k if odd else 3+k
        if (end != encode(starts, target, phases, not odd)
                or out != [(t, 6+k, 'O'+str(k))]
                or hits != [(t+2, slot, f'W{k}.0'), (t+5, slot, f'X{k}')]):
            raise ValueError((pair, phases, odd, out, hits))
        if run(graph, end, reverse=True)[0] != q:
            raise ValueError("Reverse check failed")
        muted, control_out, _ = run(graph, q, block=True)
        if control_out != out or muted != encode(starts, pair[::-1], phases, not odd):
            raise ValueError("Control affected another part of the circuit")
        checked += 1
        changed += replay.value(target[0]) != replay.value(pair[1])
    return dict(graph=graph, starts=starts, stride=STRIDE, checked=checked,
                changed=changed, observer=observer())


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), indent=2)+"\n", encoding="utf-8")
