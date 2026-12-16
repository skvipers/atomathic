"""R107–108, R110. Local arrival detectors and physical probes of the R106 triple."""
from collections import Counter
from functools import lru_cache
from itertools import permutations, product
import json

from experiments.paths import TRIALS
from experiments.logic import assembly
from experiments.observers import packet_clock as packet

DATA = TRIALS / 'readout_trials.json'
P = assembly.PORTS
WORDS = tuple(product(range(2), repeat=3))
NAMES = "AKBCS"
# K starts five hops from node 2, S seven hops. Vertices are zero-based.
K, S = (22, 21), (16, 15)


def start(bits):
    return tuple((P[4][b], 4) for b in bits)


def baseline(bits):
    q = start(bits)
    frames = [q]
    for _ in range(22):
        q = packet.forward(P, q)
        frames.append(q)
    return frames


def signatures():
    """Scan all cyclic local histories, including those crossing a period boundary."""
    targets = {baseline(b)[-1]: ''.join(map(str, b)) for b in WORDS}
    seen, periods, streams = set(), [], []
    moving = []
    for q in product(assembly.EDGES, repeat=3):
        if q in seen:
            continue
        path = list(packet.cycle(P, q))
        seen.update(path)
        periods.append(len(path))
        local = [[] for _ in P]
        for i, state in enumerate(path):
            a, b, (u, v) = state
            local[v].append((u, int(v in (a[1], b[1])), targets.get(state)))
            # Histories of the just-arrived pulse, most recent departure first.
            history = []
            for j in range(8):
                (_, src), x, y = path[(i-1-3*j) % len(path)]
                history.append((src, (x[1] == src)+(y[1] == src)))
            moving.append((state in targets, history))
        streams.extend((v, seq) for v, seq in enumerate(local) if seq)
    result = {}
    for mode in ('busy', 'port'):
        samples = []
        for v, seq in streams:
            symbols = ''.join(str(flag if mode == 'busy' else P[v].index(u))
                              for u, flag, _ in seq)
            # At any fixed node a word ends at the instant of an arrival.
            text = symbols * (1 + (64 + len(seq)-1)//len(seq))
            for i, (_, _, target) in enumerate(seq):
                end = len(text)-len(seq)+i+1
                samples.append((v, text[end-64:end], target))
        hits = [(v, word, b) for v, word, b in samples if b is not None]
        patterns = []
        for v, word, b in hits:
            for k in range(1, 65):
                if not any(j == v and w.endswith(word[-k:]) and tag is None
                           for j, w, tag in samples):
                    patterns.append(dict(node=v, suffix=word[-k:], bits=b))
                    break
            else:
                raise ValueError("Increase the history limit")
        width = max(len(r['suffix']) for r in patterns)
        def false_count(k):
            keys = {(v, w[-k:]) for v, w, _ in hits}
            return sum(tag is None and (v, w[-k:]) in keys for v, w, tag in samples)
        result[mode] = dict(width=width, shorter=false_count(width-1), false=false_count(width),
                            patterns=patterns)
    tagged = sum(hit != (history[7] == (4, 2)) for hit, history in moving)
    binary = [(hit, tuple((v, bool(c)) for v, c in h)) for hit, h in moving]
    wanted = {h for hit, h in binary if hit}
    binary_false = sum(not hit and h in wanted for hit, h in binary)
    return dict(states=len(seen), cycles=len(periods), periods=dict(Counter(periods)),
                tag_errors=tagged, binary_false=binary_false, **result)


def shift(register, departure):
    """Seven bits held locally by the moving pulse. No global clock input."""
    (_, v), x, y = departure
    trigger = v == x[1] == y[1] == 4
    return ((register << 1) & 127) | int(trigger), bool(register & 64)


def augmented():
    rows = [list(row) for row in P]
    for first, last in [(9, 16), (17, 22)]:
        rows[1].append(first)
        for v in range(first, last+1):
            rows.append([1 if v == first else v-1] + ([v+1] if v < last else []))
    return tuple(map(tuple, rows))


EXT = augmented()


def original_candidates(count):
    """Fixed order A, auxiliaries, B, C. Stop testing a start at its first error."""
    refs = [baseline(bits) for bits in WORDS]
    accepted = []
    for aux in product(assembly.EDGES, repeat=count):
        for ref in refs:
            a, b, c = ref[0]
            q = [a, *aux, b, c]
            t = 0
            for i in range(7*len(q)+1):
                u, v = q.pop(0)
                hit = any(j == v for _, j in q)
                q.append((v, packet.turn(P, u, v, hit)))
                if not 1 <= i % len(q) <= count:
                    t += 1
                    if q[-1] != ref[t][-1]:
                        break
            else:
                continue
            break
        else:
            accepted.append(aux)
    return dict(extra=count, tried=len(assembly.EDGES)**count, accepted=accepted)


def boot(bits):
    a, b, c = start(bits)
    return a, K, b, c, S


def run(bits, *, ignore=None, skip=None, stop=53, order=None, ports=EXT, hide40=()):
    """Control: ignore meetings of probes with a specific data carrier until it leaves."""
    q = list(boot(bits))
    frames = [tuple(q)]
    carriers = set()
    for t in range(1, stop+1):
        if t == 37 and order is not None:
            q[0], q[2], q[3] = (q[i] for i in order)
            frames[-1] = tuple(q)
        if t == 37 and ignore is not None:
            carriers = {j for j in (0, 2, 3) if q[j][1] == ignore}
        i = (t-1) % 5
        u, v = q[i]
        others = {j for j, (_, w) in enumerate(q) if j != i and w == v}
        if i in carriers:
            others -= {1, 4}
        if i in (1, 4):
            others -= carriers
        carriers.discard(i)
        if t == 40:
            others.difference_update(hide40)
        q[i] = v, packet.turn(ports, u, v, bool(others) and t != skip)
        frames.append(tuple(q))
    return frames


def result(frames):
    def occupied(t, v):
        return int(any(w == v for _, w in frames[t]))
    return [occupied(43, 8), occupied(53, 8), occupied(53, 0)]


def trial(bits):
    ref = baseline(bits)
    frames = run(bits)
    t = 0
    for i, frame in enumerate(frames[1:37]):
        if NAMES[i % 5] in 'ABC':
            t += 1
            if frame[i % 5] != ref[t][-1]:
                raise ValueError("Data path changed before reading")
    value = assembly.read(ref[-1])
    if t != 22 or result(frames) != [value >> 1, value & 1, int(value == 0)]:
        raise ValueError("Wrong result")
    # Keep the new port ordering but remove both probes as a separate control.
    bare = list(start(bits))
    for j in range(22):
        u, v = bare.pop(0)
        bare.append((v, packet.turn(EXT, u, v, any(w == v for _, w in bare))))
        if bare[-1] != ref[j+1][-1]:
            raise ValueError("Static port change affected the reference")
    changed = {}
    for k in range(37, 54):
        out = result(run(bits, skip=k))
        if out != result(frames):
            changed[k] = out
    swapped = [run(bits, order=order) for order in permutations((0, 2, 3))]
    fast = [int(f[37][1] == (2, 6)) for f in swapped]
    return dict(bits=bits, value=value, start=frames[0], result=result(frames),
                reordered=[result(f) for f in swapped], fast=fast,
                ignoreLow=result(run(bits, ignore=1)), ignoreHigh=result(run(bits, ignore=2)),
                changed=changed)


def study():
    return dict(detector=signatures(), attempts=[original_candidates(n) for n in (1, 2, 3)],
                ports=EXT, names=NAMES, trials=[trial(b) for b in WORDS])


@lru_cache(maxsize=1)
def example():
    return json.loads(DATA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), indent=2)+"\n", encoding="utf-8")
