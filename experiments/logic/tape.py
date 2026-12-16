"""R153–154, R156–160. Reversible tape, with optional links to the R146 circuit."""
from collections import Counter
from functools import lru_cache
from itertools import product
import json
from math import lcm

from experiments.paths import TRIALS
from experiments.logic import branch
from experiments.logic import fused
from experiments.logic import replay
from experiments.logic import rewrite
from experiments.logic import wake

DATA = TRIALS / 'tape_trials.json'
STEP, JOINT = 12, 90
DELTA = (1, -1)  # 0 right, 1 left
OUT, BACK = 'W2.1', 'W2.4'
SEND, RECEIVE = 'input', 'commit'


def program():
    g, starts = replay.loop(3, stride=JOINT, detour=18)
    branch.install_switches(g, starts, fused.RELEASE)
    rewrite.install_writes(g, starts, fused.RELEASE, 13)
    # A head on its 'old bit = 1' path crosses the selected r lane.
    g[SEND], g[RECEIVE] = [], []
    for b in (0, 1):
        prefix, index = starts[1][0][b][1].split('.')
        pos = int(index)+68
        prev, nxt = f'{prefix}.{pos-1}', f'{prefix}.{pos+4}'
        for j in range(pos, pos+4):
            del g[f'{prefix}.{j}']
        g[prev][1], g[nxt][0] = SEND, RECEIVE
        for path in (f'keep{b}', f'flip{b}'):
            replay.wire(g, SEND, [path+'a', path+'b'], RECEIVE)
        g[SEND].extend([f'flip{b}a', prev, f'keep{b}a'])
        g[RECEIVE].extend([f'keep{b}b', nxt, f'flip{1-b}b'])
    return g, starts


def network(n, joint=False):
    if n < 2:
        raise ValueError("At least two cells required")
    g, starts = program() if joint else ({}, None)
    stride = JOINT if joint else STEP
    read_end = 74 if joint else 3
    write = read_end+3
    tail = write+3
    heads, bits = [], []
    for i in range(n):
        def name(s):
            return f'{i}:{s}'

        def link(src, key, distance, dst):
            return replay.wire(g, src, (name(f'{key}.{j}') for j in range(1, distance)), dst)

        r, l, u, v = map(name, 'RLUV')
        g[r], g[l], g[u], g[v] = [], [], [], []
        # Storage pulse at R and L iff the old bit is one. Both rails visit U,V.
        one = link(v, 'one', stride-tail+1, r)
        read = link(r, 'read', read_end, l)
        to_write = link(l, 'toWrite', 2, u)
        zero = link(v, 'zero', stride-3, u)
        z = stride-tail+1
        bits.append([(zero[z-1], zero[z]), (one[-2], r)])
        g[r].extend([one[-2], read[1]])
        g[l].extend([read[-2], to_write[1]])
        for b, (prev, nxt) in enumerate([(zero[-2], zero[1]), (to_write[-2], one[1])]):
            solo = link(u, f's{b}', 3, v)
            flip = link(u, f'f{b}', 3, v)
            g[u].extend([flip[1], prev, solo[1]])
            g[v].extend([solo[-2], nxt, name(f'f{1-b}.2')])

        heads.append([])
        for d in (0, 1):
            # Two paths per heading, joined into heading d XOR old bit.
            incoming = f'{(i-DELTA[d]) % n}:move{d}.{stride-tail-1}'
            heads[i].append((incoming, r))
            for b in (0, 1):
                link(r, f'h{d}{b}', read_end, l)
            a = link(l, f'arm{d}', 3, u)
            w = link(u, f'pass{d}', 3, v)
            move = link(v, f'move{d}', stride-tail, f'{(i+DELTA[d]) % n}:R')
            g[r].extend([name(f'h{d}1.1'), incoming, name(f'h{d}0.1')])
            g[l].extend([name(f'h{d}0.{read_end-1}'), a[1], name(f'h{1-d}1.{read_end-1}')])
            g[u].extend([a[-2], w[1]])
            g[v].extend([w[-2], move[1]])
        if joint:
            attach(g, name)
    return dict(graph=g, heads=heads, bits=bits, starts=starts, stride=stride)


def attach(g, name):
    """The head moves first. It reads W2, then drives the selected word's r bit."""
    for d, b in product(range(2), repeat=2):
        def rail(t):
            return name(f'h{d}{b}.{t}')
        for release in fused.RELEASE:
            t = release+2
            for j in range(t, t+4):
                del g[rail(j)]
            g[rail(t-1)][1], g[rail(t+4)][0] = OUT, BACK
            key = f'{release}.{b}.'
            solo, hit, other = key+'s'+str(d), key+'h'+str(d), key+'h'+str(1-d)
            for path in (solo, hit):
                replay.wire(g, OUT, [name(path+'a'), name(path+'b')], BACK)
            g[OUT].extend([name(hit+'a'), rail(t-1), name(solo+'a')])
            g[BACK].extend([name(solo+'b'), rail(t+4), name(other+'b')])
        if b:
            for t, node in [(69, SEND), (72, RECEIVE)]:
                del g[rail(t)]
                g[rail(t-1)][1], g[rail(t+1)][0] = node, node
                g[node].extend([rail(t-1), rail(t+1)])


def encode(model, tape, pos, direction, words=None, phases=(2, 0, 1), order=branch.ORDER):
    if len(tape) != len(model['bits']) or (words is None) != (model['starts'] is None):
        raise ValueError('Tape or program does not match the circuit')
    q = [model['heads'][pos][direction]]
    if words is not None:
        q.extend(branch.encode(model['starts'], words, phases, order))
    return q+[row[int(b)] for row, b in zip(model['bits'], tape)]


def prediction(tape, pos, direction, words=None, order=branch.ORDER, *,
               read=True, write=True, steer=True, feedback=True):
    """Reference step, separate from all port calculations."""
    b = int(tape[pos])
    d = direction ^ (b if read else 0)
    if write:
        tape = tape[:pos]+str(1-b)+tape[pos+1:]
    if words is not None:
        k = replay.value(words[order[0]])
        d ^= int(steer and k == 2)
        words, order = fused.prediction(words, order, False, 0)
        if feedback and b:
            j = order[0]
            updated = list(words)
            updated[j] = f'{int(words[j],2)^4:03b}'
            words = tuple(updated)
    return tape, (pos+DELTA[d]) % len(tape), d, words, order


def period_and_drift(tape, pos, direction):
    """Return the exact number of head steps and sign of net displacement."""
    n = len(tape)
    sign = DELTA[direction]
    if tape[(pos-sign) % n] == '0':
        # Finish the interrupted three-step block.
        count = 2 if tape[pos] == '1' else 1
        for _ in range(count):
            tape, pos, direction = prediction(tape, pos, direction)[:3]
        sign = DELTA[direction]
    word = ''.join(tape[(pos+sign*i) % n] for i in range(n-1))
    doubled = word+word.translate(str.maketrans('01', '10'))
    rotation = (doubled+doubled).index(doubled, 1)
    return 2*lcm(n, rotation), sign


def configurations(n):
    for bits, pos, d in product(range(1 << n), range(n), range(2)):
        yield f"{bits:0{n}b}", pos, d


def orbits(n):
    seen, periods = set(), Counter()
    for start in configurations(n):
        if start in seen:
            continue
        x, path, shift = start, [], 0
        while x not in seen:
            seen.add(x)
            path.append(x)
            x = prediction(*x)[:3]
            shift += DELTA[x[2]]
        if x != start or len({p for _, p, _ in path}) != n:
            raise ValueError("Missing address or incomplete cycle")
        for state in path:
            length, sign = period_and_drift(*state)
            if length != len(path) or 2*shift != sign*length:
                raise ValueError("Period or drift mismatch")
        periods[len(path)] += 1
    return dict(n=n, states=len(seen), cycles=dict(periods), maximum=max(periods))


def plain_trials(n):
    model = network(n)
    g = model['graph']
    back = branch.turn_table(g, reverse=True)
    tables = {}
    for read, write in product((False, True), repeat=2):
        muted = {f"{i}:{v}" for i in range(n) for v in 'RLUV'
                 if not (read if v in 'RL' else write)}
        tables[read, write] = branch.turn_table(g, muted_nodes=muted)
    checked = 0
    for tape, pos, d in configurations(n):
        q = encode(model, tape, pos, d)
        for (read, write), table in tables.items():
            end = branch.run(table, q, STEP)[0]
            expect = prediction(tape, pos, d, read=read, write=write)
            if end != encode(model, *expect[:3]):
                raise ValueError((tape, pos, d, read, write))
            if read and write and branch.run(back, end, STEP, reverse=True)[0] != q:
                raise ValueError("Inverse failed")
        checked += 1
    return checked


def joint_trials():
    model = network(3, joint=True)
    graph = model['graph']
    table = branch.turn_table(graph)
    back = branch.turn_table(graph, reverse=True)
    checked = 0
    for words, phases, b, d in product(fused.WORDS, wake.PHASES, '01', range(2)):
        tape = b+'01'
        q = encode(model, tape, 0, d, words, phases)
        end, events, _ = branch.run(table, q, JOINT)
        t, p, heading, w, order = prediction(tape, 0, d, words)
        k = replay.value(words[0])
        if (end != encode(model, t, p, heading, w, phases, order)
                or events != [(fused.RELEASE[phases[k]], 10+k, f'O{k}')]):
            raise ValueError((words, phases, tape, d, events))
        if branch.run(back, end, JOINT, reverse=True)[0] != q:
            raise ValueError("Joint inverse failed")
        checked += 1
    return checked


def study():
    return dict(plain=[dict(n=n, checked=plain_trials(n)) for n in range(2, 10)],
                joint=joint_trials(), orbits=[orbits(n) for n in range(2, 13)])


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), indent=2)+"\n", encoding="utf-8")
