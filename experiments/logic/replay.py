"""R121 and R125–128. Re-entrant probes and a reversible word loop."""
from functools import lru_cache
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.observers import packet_clock
from experiments.logic import wake

DATA = TRIALS / 'replay_trials.json'
WORDS = tuple(f"{i:03b}" for i in range(8))
TAGS = WORDS
STRIDE = 30


def value(word):
    return sum(bit != word[0] for bit in word[1:])


def wire(g, src, middle, dst):
    chain = [src, *middle, dst]
    for u, v, w in zip(chain, chain[1:], chain[2:]):
        if v in g:
            raise ValueError(f"duplicate node {v}")
        g[v] = [u, w]
    return chain


def rings(g, detour=3):
    """Three pairs of visits. The two possible signal paths rejoin at every pair."""
    if detour < 3 or detour % 3:
        raise ValueError("The detour must span whole turns of the three-node ring")
    for k in range(3):
        a, b, c = [wake.ring(k, i) for i in range(3)]
        o, x = 'O'+str(k), 'X'+str(k)
        g[a], g[b], g[c] = [o, c, b, x], [a, c], [b, a]
        middle = [f"W{k}.{i}" for i in range(detour-3)]
        wire(g, a, [o, *middle, x], a)
    for tag in TAGS:
        a = wake.ring(int(tag[1])+int(tag[2]), 0)
        incoming = 'T'+tag
        for i in range(3):
            s = tag+str(i)
            # If W arrives just behind A, A sees W both times, otherwise neither.
            g[a].extend(['D'+s, incoming, 'E'+s])
            for start, end in [('D', 'F'), ('E', 'U')]:
                extra = [f"{start}{s}.{j}" for j in range(detour-3)]
                wire(g, a, [start+s, *extra, end+s], a)
            incoming = 'N'+s if i < 2 else 'Z'+tag
            g[a].extend(['U'+s, incoming, 'F'+s])
            if i < 2:
                wire(g, a, [incoming, 'M'+s, 'I'+s], a)
                incoming = 'I'+s


def loop(size=2, *, stride=STRIDE, detour=3):
    """Build a periodic program with one three-pulse register per word."""
    if size < 1:
        raise ValueError("Empty program")
    period = stride*size
    # Three visits are each prolonged by the increase in detour length.
    back_h_time = 26+3*(detour-3)
    if stride < back_h_time+2 or period % 3:
        raise ValueError("Words need separate slots and a phase-aligned full loop")
    g, lanes = {}, {}
    rings(g, detour)
    for r in '01':
        h, y, back_y, back_h = (s+r for s in ('H', 'Y', 'V', 'K'))
        for d in '01':
            key = r+d
            wire(g, h, ['L'+key], y)
            wire(g, back_y, ['P'+key], back_h)
            for e in '01':
                tag = key+e
                a = wake.ring(int(d)+int(e), 0)
                wire(g, y, ['Q'+tag, 'T'+tag], a)
                wire(g, a, ['Z'+tag], back_y)

        def line(src, name, steps, dst):
            return wire(g, src, [f"{name}{r}.{i}" for i in range(1, steps)], dst)

        # H at 0, Y at 2, V two sweeps before K.
        ar = line(back_h, 'A', period-back_h_time, h)
        bf = line(h, 'B', back_h_time, back_h)
        br = line(back_h, 'b', period-back_h_time, h)
        cf = line(y, 'C', back_h_time-4, back_y)
        cr = line(back_y, 'c', period-back_h_time+4, y)
        lanes[r] = (ar, br, cr[:-2])
        g[h] = ['L'+r+'0', ar[-2], 'L'+r+'1', br[-2], bf[1]]
        g[y], g[back_y] = [], []
        for d in '01':
            key = r+d
            g[y].extend(['Q'+key+'0', 'L'+key, 'Q'+key+'1'])
            g[back_y].extend(['Z'+key+'1', 'P'+key, 'Z'+key+'0'])
        g[y].extend([cr[-2], cf[1]])
        g[back_y].extend([cf[-2], cr[1]])
        g[back_h] = ['P'+r+'1', ar[1], 'P'+r+'0', bf[-2], br[1]]
    starts = [[[(lanes[b][slot][-2-j*stride], lanes[b][slot][-1-j*stride])
                for b in '01'] for slot in range(3)] for j in range(size)]
    return g, starts


def probes(phases):
    return [(wake.ring(k, p-1), wake.ring(k, p)) for k, p in enumerate(phases)]


def initial(starts, words, phases):
    if len(starts) != len(words) or any(w not in WORDS for w in words):
        raise ValueError("Expected one three-bit word per register")
    return [edges[int(b)] for slots, word in zip(starts, words)
            for edges, b in zip(slots, word)] + probes(phases)


def run(graph, state, rounds):
    q = list(state)
    outputs, restored = [], []
    positions = [v for _, v in state]
    for t in range(1, rounds+1):
        for j, (u, v) in enumerate(q):
            hit = positions.count(v) > 1
            w = packet_clock.turn(graph, u, v, hit)
            q[j] = v, w
            positions[j] = w
            if w.startswith('O'):
                outputs.append((t, j-len(q)+3, w))
        if t % STRIDE == 0:
            restored.append(q[-3:] == state[-3:])
    return q, outputs, restored



def answer(word, phases, offset=0):
    k = value(word)
    return (offset+(19, 12, 5)[(phases[k]+offset) % 3], k, 'O'+str(k))


def old_pairs(gap):
    """Keep A,B,C and append a second triple immediately before W0."""
    def source(word):
        return [('I'+b, 'G') for b in word]

    counts = dict(gap=gap, passed=0, same=0, correct_node=0, ready=0)
    for first, phases in product(WORDS, wake.PHASES):
        state = source(first)+probes(phases)
        before, out, _ = run(wake.GRAPH, state, gap)
        k = value(first)
        if len(out) != 1 or out[0][1:] != (k, 'O'+str(k)):
            raise ValueError("First output missing")
        for second in WORDS:
            inserted = before[:3]+source(second)+before[3:]
            end, out, _ = run(wake.GRAPH, inserted, 11)
            target = value(second)
            counts['correct_node'] += [event[2] for event in out] == ['O'+str(target)]
            passed = len(out) == 1 and out[0][1:] == (target, 'O'+str(target))
            counts['passed'] += passed
            counts['same'] += passed and k == target
            counts['ready'] += end[-3:] == probes([(p+gap+11) % 3 for p in phases])
    return counts


def delayed(graph, starts, gap):
    """Check a full period from the instant of insertion, even across a wrap."""
    checked = ordered = 0
    failed = None
    for first, phases in product(WORDS, wake.PHASES):
        before, out, _ = run(graph, initial(starts[:1], [first], phases), gap)
        if out != [answer(first, phases)]:
            raise ValueError("Wrong result before insertion")
        for second in WORDS:
            q = before[:3]+initial(starts[:1], [second], ()) + before[3:]
            end, out, _ = run(graph, q, 60)
            second_event = answer(second, phases, gap)
            next_event = answer(first, phases, 60)
            expected = [(t-gap, k, v) for t, k, v in sorted([second_event, next_event])]
            if end == q and out == expected:
                checked += 1
                ordered += second_event[0] < next_event[0]
            elif failed is None:
                failed = dict(first=first, second=second, phases=phases,
                              restored=end == q, expected=expected, observed=out)
    return dict(gap=gap, passed=checked, ordered=ordered, failure=failed)


def study():
    graph, starts = loop()
    cells = []
    for first, second in product(WORDS, repeat=2):
        passed = 0
        for phases in wake.PHASES:
            state = initial(starts, [first, second], phases)
            end, out, ready = run(graph, state, 60)
            expected = [answer(first, phases), answer(second, phases, STRIDE)]
            if end != state or out != expected or not all(ready):
                raise ValueError((first, second, phases))
            passed += 1
        cells.append(dict(first=first, second=second, passed=passed))
    return dict(graph=graph, starts=starts, stride=STRIDE, cells=cells,
                old=[old_pairs(gap) for gap in range(11, 15)],
                delays=[delayed(graph, starts, gap) for gap in range(19, 60)])


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), indent=2)+"\n", encoding="utf-8")
