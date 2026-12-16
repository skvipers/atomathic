"""R146–152. Conditional routing and reversible write on the same probe path."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import permutations, product
import json

from experiments.paths import TRIALS
from experiments.logic import branch
from experiments.logic import replay
from experiments.logic import rewrite
from experiments.logic import wake

DATA = TRIALS / 'fused_trials.json'
STRIDE = 75
RELEASE = (49, 27, 5)
SWITCH = frozenset(f"W0.{i}" for i in range(12))
WRITE = frozenset(node for k in range(3) for node in (f"W{k}.12", f"X{k}"))
STATIONS = SWITCH | WRITE
WORDS = tuple(product(replay.WORDS, repeat=3))


def network(gated=False):
    graph, starts = replay.loop(3, stride=STRIDE+int(gated), detour=18)
    branch.install_switches(graph, starts, (5,) if gated else RELEASE)
    rewrite.install_writes(graph, starts, RELEASE, 13)
    return graph, starts


def prediction(words, order, gated, phase, *, swap=True, write=True):
    """Reference only. Does not drive the graph."""
    k = replay.value(words[order[0]])
    nxt = branch.prediction(words, order, gated=gated, phase=phase, mute=not swap)
    changed = list(words)
    if write:
        j = nxt[0]
        changed[j] = f"{int(words[j], 2) ^ (4 >> k):03b}"
    return tuple(changed), nxt


def verify(gated):
    """Check all marked instruction boundaries, including the six slot orders."""
    graph, starts = network(gated)
    stride = STRIDE+int(gated)
    normal = branch.turn_table(graph)
    backward = branch.turn_table(graph, reverse=True)
    controls = [(branch.turn_table(graph, muted_nodes=disabled), swap, write)
                for disabled, swap, write in [(SWITCH, False, True), (WRITE, True, False),
                                               (STATIONS, False, False)]]
    checked = swaps = controls_checked = inversions = 0
    for words in WORDS:
        for phases in wake.PHASES:
            p = phases[0]
            nxt_phases = tuple((v+stride) % 3 for v in phases)
            for order in permutations(branch.ORDER):
                q = branch.encode(starts, words, phases, order)
                end, out, hits = branch.run(normal, q, stride, stations=STATIONS)
                updated, nxt = prediction(words, order, gated, p)
                k = replay.value(words[order[0]])
                t = RELEASE[phases[k]]
                chosen = 3*nxt[0]+k
                swapped = nxt[0] == order[2]
                expected_hits = []
                if swapped:
                    for i, pos in enumerate((1, 2, 2, 1)):
                        for bit in range(3):
                            j = i*3+bit
                            expected_hits.append((t+2+j, 3*order[pos]+bit, f'W0.{j}'))
                expected_hits.extend([(t+14, chosen, f'W{k}.12'), (t+17, chosen, f'X{k}')])
                if (end != branch.encode(starts, updated, nxt_phases, nxt)
                        or out != [(t, 9+k, f'O{k}')] or hits != expected_hits):
                    raise ValueError((words, order, phases, hits, out))
                checked += 1
                swaps += swapped
                if order != branch.ORDER:
                    continue
                if branch.run(backward, end, stride, reverse=True)[0] != q:
                    raise ValueError("Inverse failed")
                inversions += 1
                for table, swap, write in controls:
                    ctrl, signals, _ = branch.run(table, q, stride)
                    cw, co = prediction(words, order, gated, p, swap=swap, write=write)
                    if ctrl != branch.encode(starts, cw, nxt_phases, co) or signals != out:
                        raise ValueError("Control failed")
                    controls_checked += 1
    return dict(graph=graph, starts=starts, stride=stride, checked=checked, swaps=swaps,
                controls=controls_checked, inversions=inversions)


def cycle(words, gated=False, phase=0, **controls):
    """The address order tracks the physical identities of entire triples."""
    order = branch.ORDER
    start = words, order, phase
    path = []
    while True:
        path.append((words, order, phase))
        words, order = prediction(words, order, gated, phase, **controls)
        phase = (phase+int(gated)) % 3
        if (words, order, phase) == start:
            return path
        if len(path) >= 512*6*3:
            raise ValueError("No return in the finite program space")


def period(seq):
    return next(i for i in range(1, len(seq)+1)
                if len(seq) % i == 0 and seq[:i]*(len(seq)//i) == seq)


def statistics(gated):
    periods, gaps, readings = Counter(), Counter(), Counter()
    for words in WORDS:
        for phase in range(3 if gated else 1):
            path = cycle(words, gated, phase)
            addresses = [order[0] for _, order, _ in path]
            visible = [tuple(w[i] for i in order) for w, order, _ in path]
            outputs = [replay.value(row[0]) for row in visible]
            gap = branch.intervals(addresses)
            periods[len(path)] += 1
            gaps[gap] += 1
            readings[(len(path), period(visible), period(outputs))] += 1
    return dict(periods=dict(periods), gaps=dict(gaps),
                readings=[[*key, count] for key, count in sorted(readings.items())])


def reduced_step(state):
    a, b, c = state
    k = a.bit_count()
    if k == 0:
        b, c = c, b
    return b ^ (3, 2, 1)[k], c, a


def observer():
    paths = rewrite.cycles(product(range(4), repeat=3), reduced_step)
    streams = [''.join(str(a.bit_count()) for a, _, _ in path) for path in paths]
    windows = []
    for n in range(1, 65):
        groups = defaultdict(set)
        for text in streams:
            repeated = text*(2+n//len(text))
            for i in range(len(text)):
                groups[repeated[i:i+n]].add(repeated[i+n])
        ambiguous = {key: sorted(v) for key, v in groups.items() if len(v) > 1}
        windows.append(dict(width=n, histories=len(groups), ambiguous=ambiguous))
        if not ambiguous:
            break
    if len(groups) != 64 or ambiguous:
        raise ValueError("Output history did not identify every reduced state")
    return dict(streams=streams, windows=windows,
                forecast={key: next(iter(v)) for key, v in groups.items()})


def study():
    data = {}
    for key, gated in [('plain', False), ('gated', True)]:
        data[key] = dict(**verify(gated), **statistics(gated))
    data['observer'] = observer()
    return data


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), indent=2)+"\n", encoding="utf-8")
