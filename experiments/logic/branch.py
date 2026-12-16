"""R138, R141–144. A probe permutes two pending instructions in a closed queue."""
from collections import Counter
from functools import lru_cache
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.logic import replay
from experiments.logic import wake

DATA = TRIALS / 'branch_trials.json'
STRIDE = 66
RELEASE = (43, 24, 5)
ORDER = (0, 1, 2)


def network(gated=False):
    graph, starts = replay.loop(3, stride=STRIDE+int(gated), detour=15)
    install_switches(graph, starts, (5,) if gated else RELEASE)
    return graph, starts


def install_switches(graph, starts, releases):
    # W0 visits six split nodes, then six join nodes. Offset the two
    # waiting words in time so no two data pulses ever have to share a port.
    for release in releases:
        for i in range(6):
            slot, bit = 1+i//3, i % 3
            split, join = f"W0.{i}", f"W0.{i+6}"
            for b in (0, 1):
                prefix, pos = starts[slot][bit][b][1].split('.')
                start = int(pos)+release+1+i
                before, after = f"{prefix}.{start-1}", f"{prefix}.{start+7}"
                for t in range(start, start+7):
                    del graph[f"{prefix}.{t}"]
                graph[before][1], graph[after][0] = split, join
                key = f"{release}.{b}."
                solo = key+'s'+str(i)
                hit = key+'h'+str(i)
                other = key+'h'+str((i+3) % 6)
                replay.wire(graph, split, [solo+str(t) for t in range(1, 6)], join)
                # The near-to-far path has nine edges, the reverse has three.
                target = (i+3) % 6
                replay.wire(graph, split, [hit+str(t) for t in range(1, 6+target-i)],
                            f"W0.{6+target}")
                graph[split].extend([hit+'1', before, solo+'1'])
                graph[join].extend([solo+'5', after, other+str(5+i-target)])


def prediction(words, order, *, gated=False, phase=0, mute=False):
    a, b, c = order
    if not mute and (not gated or phase == 2) and replay.value(words[a]) == 0:
        return c, b, a
    return b, c, a


def encode(starts, words, phases, order=ORDER):
    slots = [starts[order.index(i)] for i in ORDER]
    return replay.initial(slots, words, phases)


def turn_table(graph, reverse=False, mute=False, *, muted_nodes=()):
    table = {}
    for v, row in graph.items():
        station = v.startswith('W0.')
        for i, u in enumerate(row):
            a, b = row[(i+1) % len(row)], row[i-1]
            if reverse:
                a, b = b, a
            if (mute and station) or v in muted_nodes:
                b = a
            table[u, v] = ((v, a), (v, b))
    return table


def run(table, initial, rounds=STRIDE, *, reverse=False, stations=None):
    q = [(v, u) for u, v in initial] if reverse else list(initial)
    # Reverse steps must query occupancy at the original sources of the
    # inverse transitions, with all other slots still in their current states.
    locations = [v for _, v in initial]
    order = range(len(q)-1, -1, -1) if reverse else range(len(q))
    events, contacts = [], []
    for t in range(1, rounds+1):
        for j in order:
            edge = q[j]
            locations[j] = None
            v = edge[1]
            hit = v in locations
            if hit and (v.startswith('W0.') if stations is None else v in stations):
                contacts.append((t, j, v))
            q[j] = table[edge][hit]
            locations[j] = v if reverse else q[j][1]
            if not reverse and q[j][1].startswith('O'):
                events.append((t, j, q[j][1]))
    if reverse:
        q = [(v, u) for u, v in q]
    return q, events, contacts


def intervals(sequence):
    if set(sequence) != set(ORDER):
        return None
    n = len(sequence)
    return max(next(d for d in range(1, n+1) if sequence[(i+d) % n] == address)
               for i, address in enumerate(sequence))


def rules():
    rows = []
    for mask in product((0, 1), repeat=3):
        stuck = 0
        for words in product(replay.WORDS, repeat=3):
            order, path = ORDER, []
            while not path or order != ORDER:
                a, b, c = order
                path.append(a)
                order = (c, b, a) if mask[replay.value(words[a])] else (b, c, a)
            stuck += intervals(path) is None
        rows.append(dict(mask=mask, stuck=stuck))
    return rows


def verify(gated):
    graph, starts = network(gated)
    stride = STRIDE+int(gated)
    forward, backward = turn_table(graph), turn_table(graph, reverse=True)
    mute = turn_table(graph, mute=True)
    paths, gaps = Counter(), Counter()
    checks = swaps = controls = 0
    for words in product(replay.WORDS, repeat=3):
        for start_phase in wake.PHASES:
            phases, order = start_phase, ORDER
            initial = q = encode(starts, words, phases)
            seq = []
            while True:
                seq.append(order[0])
                k = replay.value(words[order[0]])
                release = RELEASE[phases[k]]
                next_order = prediction(words, order, gated=gated, phase=phases[0])
                next_phases = tuple((p+stride) % 3 for p in phases)
                end, out, hits = run(forward, q, stride)
                changed = next_order[0] == order[2]
                expected_hits = []
                if changed:
                    # Each waiting bit leaves one split node and the opposite join.
                    for group, pos in enumerate((1, 2, 2, 1)):
                        for bit in range(3):
                            i = 3*group+bit
                            expected_hits.append((release+2+i, 3*order[pos]+bit, f"W0.{i}"))
                if (end != encode(starts, words, next_phases, next_order)
                        or out != [(release, 9+k, 'O'+str(k))] or hits != expected_hits):
                    raise ValueError((words, phases, order, hits, out))
                if len(seq) == 1:
                    if run(backward, end, stride, reverse=True)[0] != initial:
                        raise ValueError("Inverse failed")
                    plain, plain_out, _ = run(mute, initial, stride)
                    if plain_out != out or plain != encode(starts, words, next_phases, (1, 2, 0)):
                        raise ValueError("Control failed")
                    controls += 1
                checks += 1
                swaps += changed
                q, phases, order = end, next_phases, next_order
                if q == initial:
                    break
                if len(seq) >= 18:
                    raise ValueError("No return within the finite address/phase space")
            paths[''.join('ABC'[j] for j in seq)] += 1
            gaps[str(intervals(seq) or 'never')] += 1
    return dict(graph=graph, starts=starts, stride=stride, paths=dict(paths),
                gaps=dict(gaps), steps=checks, swaps=swaps, controls=controls)


def study():
    return dict(plain=verify(False), gated=verify(True), rules=rules())


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), indent=2)+"\n", encoding="utf-8")
