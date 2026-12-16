"""An internal one-error reader coupled to the Fibonacci port graph (R181, R184)."""
from functools import lru_cache
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.logic import branch
from experiments.logic import fibonacci as fib
from experiments.logic import fib_errors
from experiments.logic import fib_sensor
from experiments.logic.tape_rules import splice

DATA = TRIALS / 'fib_reader_trials.json'


def codebook(bits, size):
    """Compile the geometry once. All pairs and all single flips are accepted."""
    leaves = {}
    for pair in product(range(1 << bits), repeat=2):
        word = fib_sensor.observe(bits, *pair, size)
        for i in range(-1, size):
            signal = word if i < 0 else fib_errors.flip(word, i)
            if signal in leaves:
                raise ValueError('Ambiguous observation')
            leaves[signal] = f'{pair[0]:0{bits}b}{pair[1]:0{bits}b}{int(i >= 0)}{word}'
    return leaves


def build(bits):
    if type(bits) is not int or bits not in (1, 2, 3):
        raise ValueError('Внутренний наблюдатель доступен для ширин 1–3.')
    size = fib_errors.records()[bits-1]['correct']['length']
    leaves = codebook(bits, size)
    g, edges = fib.network(bits)
    tick = 2*bits*fib.STRIDE
    span = tick*size

    storage, faults, memory = sample_bank(g, size, tick, bits-1)
    decoder, outputs = decoder_tree(g, leaves, tick, span, (size-1)*tick+17,
                                    lambda depth, t: memory(1, t-depth*tick))
    return g, edges, decoder, outputs, storage, faults, tick


def sample_bank(g, size, tick, column, prefix='', sample=1, fault=8):
    """Two rails for N successive samples, and one optional fault marker."""
    span = tick*size

    def ring(name, length):
        for i in range(length):
            g[name(i)] = [name(i-1), name(i+1)]

    def memory(lane, t):
        if lane == 'source':
            return f'{column}:{fib.B+1}.{t}'
        return f'{prefix}{lane}.{t % span}'

    for lane in (0, 1, 'fault'):
        ring(lambda t: memory(lane, t), span)
    # A new sample slot passes the high bit of B on each addition. A single
    # circulating marker, if supplied, toggles just one slot per window.
    splice(g, memory, prefix+'sample.', sample, 'source', (0, 1), write=False)
    splice(g, memory, prefix+'fault_gate.', fault, 'fault', (0, 1), write=False)

    def slot(lane, i):
        return memory(lane, -i*tick-1), memory(lane, -i*tick)

    storage = [[slot(lane, i) for lane in (0, 1)] for i in range(size)]
    faults = [slot('fault', i) for i in range(size)]
    return storage, faults, memory


def decoder_tree(g, leaves, tick, span, begin, address, *, namespace='', long_outputs=()):
    """Compile a prefix tree whose paths write a result and rejoin reversibly."""
    size = len(next(iter(leaves)))
    prefixes = {word[:i] for word in leaves for i in range(size)}
    base = begin+3*size
    width = len(next(iter(leaves.values())))
    finish = base+8*width+3
    if finish+3*size >= span-2:
        raise ValueError('Not enough time for decoder')
    outputs = []
    stations = {}
    for i in range(width):
        t = base+8*i
        period = span if i in long_outputs else tick

        def out(lane, phase):
            if lane == 'path':
                return f'{namespace}write{i}.{phase-t}'
            return f'{namespace}out{i}.{lane}.{phase % period}'

        for lane in (0, 1):
            for j in range(period):
                g[out(lane, j)] = [out(lane, j-1), out(lane, j+1)]
        outputs.append([(out(lane, -1), out(lane, 0)) for lane in (0, 1)])
        for j in (t+1, t+4):
            stations[j] = out('path', j)
            g[stations[j]] = []
        splice(g, out, f'{namespace}out{i}.gate.', t, 'path', (0, 1), write=True)

    def tap(depth, back):
        time = finish+3*(size-depth) if back else begin+3*depth
        return address(depth, time)

    def path(start, end, names):
        chain = [start, *names, end]
        for u, v, w in zip(chain, chain[1:], chain[2:]):
            g.setdefault(v, []).extend((u, w))
        return chain[1], chain[-2]

    def fork(prefix, prev, nxt):
        depth = len(prefix)
        split, join = tap(depth, False), tap(depth, True)
        branches = []
        for digit in '01':
            child = prefix+digit
            name = namespace+child
            if child in prefixes:
                first, incoming = path(split, tap(depth+1, False), [name+'a', name+'b'])
                outgoing, last = path(tap(depth+1, True), join, [name+'c', name+'d'])
                fork(child, incoming, outgoing)
            elif child in leaves:
                value = leaves[child]
                lo, hi = begin+3*depth, finish+3*(size-depth)
                names = [stations[t] if t in stations and value[(t-base)//8] == '1'
                         else f'{namespace}leaf{child}.{t}' for t in range(lo+1, hi)]
                first, last = path(split, join, names)
            else:
                # This prefix is unreachable with at most one flip. Close the
                # spare ports, without reserving a full decoder delay for it.
                first, last = path(split, join, [name+'u', name+'v'])
            branches.append((first, last))
        g[split].extend((branches[1][0], prev, branches[0][0]))
        g[join].extend((branches[0][1], nxt, branches[1][1]))

    delay = [f'{namespace}delay.{t % span}' for t in range(finish+3*size+1, span+begin)]
    nxt, prev = path(tap(0, True), tap(0, False), delay)
    fork('', prev, nxt)
    decoder = (f'{namespace}delay.{span-1}', f'{namespace}delay.0')
    return decoder, outputs


class Reader:
    def __init__(self, bits):
        self.bits = bits
        g, self.edges, self.decoder, self.output, self.storage, self.faults, self.tick = build(bits)
        self.size = len(self.storage)
        self.nodes = len(g)
        self.degree = max(map(len, g.values()))
        self.forward = branch.turn_table(g)
        self.graph = g

    def start(self, a, b, fault=None):
        if any(type(x) is not int or not 0 <= x < 1 << self.bits for x in (a, b)):
            raise ValueError('Числа не помещаются на ленте.')
        if fault is not None and (type(fault) is not int or not 0 <= fault < self.size):
            raise ValueError('Неверный номер ошибки.')
        q = [self.decoder]+[row[0] for row in self.output+self.storage]+fib.encode(self.edges, a, b)
        if fault is not None:
            q.append(self.faults[fault])
        return q

    def read(self, q):
        if q[0] != self.decoder:
            raise ValueError('Reader did not return')
        word = ''.join(str(pair.index(edge)) for pair, edge in zip(self.output+self.storage, q[1:]))
        pos = 2*self.bits
        return dict(pair=(int(word[:self.bits], 2), int(word[self.bits:pos], 2)),
                    alarm=word[pos]=='1', corrected=word[pos+1:len(self.output)],
                    received=word[len(self.output):])

    def source(self, q):
        i = 1+len(self.output)+self.size
        return q[i:i+1+2*self.bits]

    def run(self, a, b, fault=None):
        q = self.start(a, b, fault)
        end = branch.run(self.forward, q, self.size*self.tick)[0]
        return end, self.read(end)


@lru_cache(maxsize=1)
def reader(bits):
    return Reader(bits)


def experiment(bits, a, b, mode, fault, short=False, hint=False):
    if type(bits) is not int or not 1 <= bits <= 8 or mode not in ('reader', 'flip', 'known', 'delete'):
        raise ValueError('Выберите режим и разрядность.')
    if any(type(x) is not int or not 0 <= x < (1 << bits) for x in (a, b)):
        raise ValueError('Числа не помещаются на ленте.')
    if type(short) is not bool or type(hint) is not bool:
        raise ValueError('Некорректные настройки окна.')
    record = fib_errors.records()[bits-1]
    limits = {k: record[k]['length'] for k in ('clean', 'detect', 'correct')}
    lengths = dict(reader=limits['correct'], flip=limits['correct']-short,
                   known=limits['detect'], delete=2*limits['clean'])
    count = lengths[mode]
    if fault is None and mode in ('known', 'delete'):
        raise ValueError('Выберите пропущенный отсчёт.')
    if fault is not None and (type(fault) is not int or not 0 <= fault < count):
        raise ValueError('Неверный номер ошибки.')
    signal = fib_sensor.observe(bits, a, b, count)
    stats = None
    if mode == 'reader':
        model = reader(bits)
        end, result = model.run(a, b, fault)
        received, alarm = result['received'], result['alarm']
        corrected = result['corrected']
        differences = [i for i in range(count) if received[i] != corrected[i]]
        found = {result['pair']: differences or [None]}
        solo = fib.Circuit(bits)
        reference = solo.advance(fib.encode(solo.edges, a, b), 2*bits*count)
        stats = dict(nodes=model.nodes, pulses=len(end), sweeps=count*model.tick,
                     matched=model.source(end) == reference)
    else:
        if mode == 'flip':
            received = signal if fault is None else fib_errors.flip(signal, fault)
            found = fib_errors.decode(bits, received)
        else:
            received = signal[:fault]+signal[fault+1:]
            found = fib_errors.decode(bits, received, 'delete',
                                      position=fault if mode == 'known' else None,
                                      half=int(fault >= count//2) if mode == 'delete' and hint else None)
        alarm = not any(None in places for places in found.values())
        corrected = fib_sensor.observe(bits, *next(iter(found)), count) if len(found)==1 else None
    return dict(bits=bits, a=a, b=b, mode=mode, fault=fault, short=short, hint=hint, limits=limits,
                signal=signal, received=received, alarm=alarm, corrected=corrected, stats=stats,
                candidates=[dict(pair=p, places=places) for p, places in found.items()])


def study(bits, cases):
    model = Reader(bits)
    back = branch.turn_table(model.graph, reverse=True)
    solo = fib.Circuit(bits)
    checked = 0
    for a, b in cases:
        clean = fib_sensor.observe(bits, a, b, model.size)
        reference = [fib.encode(solo.edges, a, b)]
        for _ in range(model.size):
            reference.append(solo.advance(reference[-1], 2*bits))
        for fault in [None, *range(model.size)]:
            q = start = model.start(a, b, fault)
            for expected in reference[1:]:
                q = branch.run(model.forward, q, model.tick)[0]
                if model.source(q) != expected:
                    raise ValueError(('disturbance', a, b, fault))
            word = clean if fault is None else fib_errors.flip(clean, fault)
            if model.read(q) != dict(pair=(a, b), alarm=fault is not None, corrected=clean, received=word):
                raise ValueError(('decoder', a, b, fault, model.read(q)))
            if branch.run(back, q, model.size*model.tick, reverse=True)[0] != start:
                raise ValueError(('reverse', a, b, fault))
            checked += 1
    return dict(bits=bits, samples=model.size, nodes=model.nodes, degree=model.degree,
                pulses=len(model.start(0, 0)), sweeps=model.size*model.tick, checked=checked)


if __name__ == '__main__':
    data = [study(n, product(range(1 << n), repeat=2)) for n in (1, 2)]
    data.append(study(3, [(0, 0), (1, 1), (7, 5)]))
    DATA.write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
    print(data)
