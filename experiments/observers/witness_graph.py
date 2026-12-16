"""Two physically separate sample banks and a shared decision inside a cyclic-port graph."""
from functools import lru_cache
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.logic import branch
from experiments.logic import fib_errors
from experiments.logic import fib_reader
from experiments.logic import fibonacci as fib
from experiments.logic.tape_rules import splice, sweep_network
from experiments.observers import witness

DATA = TRIALS / 'witness_graph_trials.json'
STRIDE = fib.STRIDE+16
CAUSES = ('normal', 'left', 'right', 'common', 'A0', 'A1', 'B0', 'B1', 'law')


def scenarios(prior, size, mixed):
    """All allowed explanations, regardless of which one is actually injected."""
    for cause, (high, low) in witness.traces(2, *prior, size):
        right = low if mixed else high
        yield cause, 0, high+right
        if cause == 'normal':
            for j in range(size):
                x, y = fib_errors.flip(high, j), fib_errors.flip(right, j)
                yield 'left', j, x+right
                yield 'right', j, high+y
                yield 'common', j, x+y


def diagnostic_book(prior, size, mixed):
    masks = {}
    for cause, _, word in scenarios(prior, size, mixed):
        masks.setdefault(word, set()).add(cause)
    return {word: ''.join(str(int(c in causes)) for c in CAUSES)
            for word, causes in masks.items()}


def joint_book(bits, size):
    """Assume standard addition and at most one bad sample in one bank."""
    leaves = {}
    for a, b in product(range(1 << bits), repeat=2):
        s = witness.signals(bits, a, b, size)[0]
        for j in range(-1, 2*size):
            word = s+s if j == -1 else fib_errors.flip(s+s, j)
            if word in leaves:
                raise ValueError('Two possible diagnoses')
            flags = '00' if j < 0 else '10' if j < size else '01'
            leaves[word] = f'{a:0{bits}b}{b:0{bits}b}'+flags
    return leaves


def source(bits, minus, span):
    # Two vacant stages before arithmetic leave room for a physical change
    # to the source and two non-overlapping reads of the resulting bits.
    gates = fib.gates()
    if minus:
        # Toggle the borrow on u AND NOT v. All other gates are unchanged.
        assert gates[3][0] == fib.B+1
        gates[3] = (fib.B, gates[3][1])
    g, edges, _ = sweep_network(bits, fib.HEADS, fib.LANES, [(0, ()), (0, ()), *gates])
    markers = {}
    for i, track in product(range(bits), 'AB'):
        key = track+str(i)
        def node(lane, t):
            return f'mark{key}.{t % span}' if lane == 'marker' else f'{i}:{lane}.{t}'

        for j in range(span):
            g[node('marker', j)] = [node('marker', j-1), node('marker', j+1)]
        markers[key] = (node('marker', -1), node('marker', 0))
        rail = fib.A if track == 'A' else fib.B
        splice(g, node, key+'.gate.', 1, 'marker', (rail, rail+1), write=False)
    return g, edges, markers


class Witnesses:
    """Record only, recover an unknown pair, or classify against a fixed prior."""
    def __init__(self, bits, size, *, minus=False, mixed=False, judge=False, prior=None):
        if bits < 2 or size < 1 or (judge and (minus or mixed)):
            raise ValueError('Incompatible configuration')
        if prior is not None and (bits != 2 or judge or size != 6):
            raise ValueError('Expected a two-bit diagnostic window')
        self.prior = prior
        self.bits, self.size = bits, size
        self.tick = tick = 2*bits*STRIDE
        span = tick*size
        g, self.edges, self.markers = source(bits, minus, span)
        self.banks = [
            fib_reader.sample_bank(g, size, tick, bits-1, 'left.', 6, 16),
            fib_reader.sample_bank(g, size, tick, bits-1-int(mixed), 'right.', 11, 16)]
        self.storage = self.banks[0][0]+self.banks[1][0]
        self.outputs, self.decoder = [], None
        if judge or prior is not None:
            def address(depth, t):
                bank, i = divmod(depth, size)
                return self.banks[bank][2](1, t-i*tick)

            book = joint_book(bits, size) if judge else diagnostic_book(prior, size, mixed)
            self.decoder, self.outputs = fib_reader.decoder_tree(
                g, book, tick, span, (size-1)*tick+24, address)
        self.graph = g
        self.forward = branch.turn_table(g)

    def start(self, a, b, event='normal', pos=0):
        if any(type(x) is not int or not 0 <= x < (1 << self.bits) for x in (a, b)):
            raise ValueError('Invalid start')
        if type(pos) is not int or not 0 <= pos < self.size:
            raise ValueError('Invalid fault position')
        q = [self.decoder] if self.decoder else []
        q.extend(pair[0] for pair in self.outputs+self.storage)
        q.extend(fib.encode(self.edges, a, b))
        if event in ('left', 'right', 'common'):
            if self.decoder and self.prior is None and event == 'common':
                raise ValueError('Outside the joint codebook')
            for name, bank in zip(('left', 'right'), self.banks):
                if event in (name, 'common'):
                    q.append(bank[1][pos])
        elif event in self.markers:
            q.append(self.markers[event])
        elif event != 'normal':
            raise ValueError('Unknown event')
        return q

    def tape(self, q):
        j = int(bool(self.decoder))+len(self.outputs)+len(self.storage)
        return q[j:j+2*self.bits+1]

    def read(self, q):
        verdict = None
        if self.decoder:
            if q[0] != self.decoder:
                raise ValueError('Decision pulse has not returned')
            q = q[1:]
        word = ''.join(str(pair.index(edge)) for pair, edge in zip(self.outputs+self.storage, q))
        if self.decoder:
            n = self.bits
            if self.prior is not None:
                verdict = [key for key, bit in zip(CAUSES, word) if bit == '1']
            else:
                verdict = dict(pair=(int(word[:n], 2), int(word[n:2*n], 2)),
                               channel={'00':'normal', '10':'left', '01':'right'}[word[2*n:2*n+2]])
            word = word[len(self.outputs):]
        return dict(left=word[:self.size], right=word[self.size:], verdict=verdict)

    def run(self, a, b, event='normal', pos=0):
        q = self.start(a, b, event, pos)
        return self.read(branch.run(self.forward, q, self.tick*self.size)[0])


@lru_cache(maxsize=1)
def joint():
    return Witnesses(2, witness.length(2, 'detect'), judge=True)


def check_judge():
    model = joint()
    back = branch.turn_table(model.graph, reverse=True)
    tested = 0
    for a, b in product(range(4), repeat=2):
        clean = witness.signals(2, a, b, model.size)[0]
        for j in range(-1, 2*model.size):
            channel = 'normal' if j < 0 else 'left' if j < model.size else 'right'
            q = start = model.start(a, b, channel, j % model.size)
            x, y = a, b
            for _ in range(model.size):
                q = branch.run(model.forward, q, model.tick)[0]
                x, y = y, (x+y) % 4
                if model.tape(q) != fib.encode(model.edges, x, y):
                    raise ValueError('Source affected')
            result = model.read(q)
            expected = clean+clean if j == -1 else fib_errors.flip(clean+clean, j)
            if result['left']+result['right'] != expected or result['verdict'] != dict(pair=(a,b), channel=channel):
                raise ValueError((a, b, j, result))
            if branch.run(back, q, model.tick*model.size, reverse=True)[0] != start:
                raise ValueError('Inverse failed')
            tested += 1
    return dict(cases=tested, nodes=len(model.graph), pulses=len(model.start(0,0)),
                sweeps=model.tick*model.size, degree=max(map(len, model.graph.values())))


def check_sources():
    total = 0
    for minus, mixed in product((False, True), repeat=2):
        model = Witnesses(2, 6, minus=minus, mixed=mixed)
        back = branch.turn_table(model.graph, reverse=True)
        for a, b in product(range(4), repeat=2):
            cases = [('normal', (a, b))]
            if not minus:
                cases.extend(witness.changes(2, a, b))
            for name, (x, y) in cases:
                left, lower = witness.signals(2, x, y, 6, minus)
                q = start = model.start(a, b, name)
                for _ in range(6):
                    q = branch.run(model.forward, q, model.tick)[0]
                    x, y = y, ((y-x) if minus else (x+y)) % 4
                    if model.tape(q) != fib.encode(model.edges, x, y):
                        raise ValueError('Unexpected trajectory')
                read = model.read(q)
                if (read['left'], read['right']) != (left, lower if mixed else left):
                    raise ValueError('Unexpected records')
                if branch.run(back, q, model.tick*model.size, reverse=True)[0] != start:
                    raise ValueError('Inverse failed')
                total += 1
    return total


def check_diagnostic():
    rows = []
    for mixed in (False, True):
        cases = ambiguous = 0
        for prior in product(range(4), repeat=2):
            scenarios_here = list(scenarios(prior, 6, mixed))
            for minus in (False, True):
                model = Witnesses(2, 6, prior=prior, minus=minus, mixed=mixed)
                for event, pos, word in scenarios_here:
                    if (event == 'law') != minus:
                        continue
                    result = model.run(*prior, 'normal' if minus else event, pos)
                    expected = {key for key, _, other in scenarios_here if other == word}
                    if (result['left']+result['right'] != word or set(result['verdict']) != expected):
                        raise ValueError((prior, event, pos, result))
                    cases += 1
                    ambiguous += len(expected) > 1
        rows.append(dict(mixed=mixed, cases=cases, ambiguous=ambiguous))
    return rows


if __name__ == '__main__':
    data = dict(judge=check_judge(), sources=check_sources(), diagnostic=check_diagnostic())
    DATA.write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
    print(data)
