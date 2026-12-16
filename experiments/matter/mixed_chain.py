"""R317. Mixed +1 and x2 programs on one fixed input at each depth."""
from collections import Counter
from itertools import product

from experiments.matter.adder_cost import PHASE, FLUSH, digit, pulses, window, audit_serial
from experiments.matter.adder_depth import RELAY, TRIGGER
from experiments.matter.adder_order import GATE, GATE_AT
from experiments.matter.increment import CLOCK, CLOCK_AT, RECEIVER, transmit

# One mark at residue 3, then an optional bit at residue 1. This receiver
# returns the data to residue 1, so every stage can use the same two phases.
READ = '?5352010041'


class Tape:
    """Intern equal binary strings and concatenations. Time and shifts are exact."""
    def __init__(self):
        self.nodes = []
        self.ids = {}
        self.memo = {}
        self.compiled = {}

    def node(self, part):
        if part not in self.ids:
            if isinstance(part, str):
                length, count = len(part), part.count('1')
            else:
                length = sum(self.nodes[k][1] for k in part)
                count = sum(self.nodes[k][2] for k in part)
            self.ids[part] = len(self.nodes)
            self.nodes.append((part, length, count))
        return self.ids[part]

    def send(self, key, state):
        """Apply the original rule, never inspecting an operation or bit value."""
        if (key, state) in self.memo:
            return self.memo[key, state]
        part, length, _ = self.nodes[key]
        if isinstance(part, str):
            end, shift, out, peak = transmit(state, part)
            bits = ['0']*length
            for t in out:
                bits[t] = '1'
            result = end, shift, self.node(''.join(bits)), peak
        else:
            end, shift, peak, children = state, 0, 0, []
            for child in part:
                end, delta, emitted, width = self.send(child, end)
                children.append(emitted)
                peak = max(peak, shift+width)
                shift += delta
            result = end, shift, self.node(tuple(children)), peak
        self.memo[key, state] = result
        return result

    def times(self, key, start=0):
        part, length, count = self.nodes[key]
        if not count:
            return
        if isinstance(part, str):
            for i, bit in enumerate(part):
                if bit == '1':
                    yield start+i
        else:
            for child in part:
                yield from self.times(child, start)
                start += self.nodes[child][1]

    def compile(self, symbol, level, gate, word):
        """Expand backwards. A gate j makes a conditional zero at receiver j."""
        if symbol != '?':
            word = ''
        if level < gate:
            gate = 0
        args = symbol, level, gate, word
        if args not in self.compiled:
            if not level:
                if symbol == '?':
                    wave = ['0']*192
                    for t in pulses(word):
                        wave[t] = '1'
                    key = self.node(''.join(wave))
                else:
                    key = self.node(CLOCK[int(symbol)])
            else:
                if level == gate:
                    expansion = '' if symbol == '?' else GATE[int(symbol)]
                else:
                    expansion = READ if symbol == '?' else RELAY[int(symbol)]
                key = self.node(tuple(self.compile(c, level-1, gate, word) for c in expansion))
            self.compiled[args] = key
        return self.compiled[args]

    def frame(self, depth, gate, word):
        return self.node((self.compile('3', depth, gate, word),
                          self.compile('?', depth, gate, word), self.node('000000')))

def audit():
    """Finite certificate. All checks use the pair rule, including silent gaps."""
    def require(ok):
        if not ok:
            raise ArithmeticError('Invalid mixed-chain certificate')

    audit_serial()
    for s in PHASE+RECEIVER:
        require(transmit(s, '000000')[:3] == (s, 0, ()))
    for k, s in product(range(6), PHASE):
        end, _, out, _ = transmit(s, CLOCK[k])
        require(len(CLOCK[k]) == 48 and end == s and out == (CLOCK_AT[k],)
                and 36 <= out[0] <= 43 and out[0] % 6 == k)
    for code, positions in ((RELAY, TRIGGER), (GATE, GATE_AT), ((READ,), (5,))):
        for k, word in enumerate(code):
            for c, x in product(range(2), range(2) if word == READ else (0,)):
                s, events = RECEIVER[c], []
                for i, t in enumerate(word):
                    offset = (1 if x else -1) if t == '?' else int(t)
                    s, _, out, _ = window(s, offset)
                    events.extend((i, u) for u in out)
                    require(transmit(s, '000000')[:3] == (s, 0, ()))
                if word == READ:
                    carry, bit = divmod(x+c, 2)
                    delay = 1
                else:
                    carry, bit = c, int(code is RELAY or c == 0)
                    delay = k or 6
                require(0 < positions[k] < len(word)-1)
                require(events == [(positions[k], delay)]*bit and s == RECEIVER[carry])
    return dict(clock=12, relay=12, gate=12, read=4, adder=10)


def lengths(depth):
    """Number of mandatory pulses in E^j(3?) for j from zero to depth."""
    counts = Counter('3?')
    result = []
    for _ in range(depth+1):
        result.append(sum(counts.values())-1)
        new = Counter()
        for k, freq in counts.items():
            for t in READ if k == '?' else RELAY[int(k)]:
                new[t] += freq
        counts = new
    return result


def decode(times):
    if not times:
        return None
    if tuple(t % 6 for t in times) not in ((3,), (3, 1)):
        raise ArithmeticError('Unexpected output frame')
    return len(times)-1


def program_for(value):
    """Shortest +/* string from zero, where * denotes doubling."""
    if type(value) is not int or value < 0:
        raise ValueError('Expected a nonnegative integer')
    if not value:
        return ''
    return '+'+''.join('*+' if b == '1' else '*' for b in bin(value)[3:])


def distinct(depth):
    """Count attainable results from zero, including zero itself."""
    a, b = 1, 2
    for _ in range(depth):
        a, b = b, a+b
    return a


def experiment(a, b, cin, width, program, target=None):
    if target is not None:
        if type(target) is not int or not 0 <= target <= 255 or (a, b, cin, width) != (0, 0, 0, 1):
            raise ValueError('Для сборки из нуля введите целое число от 0 до 255.')
        program = program_for(target)
    if type(program) is not str or len(program) > 16 or set(program)-set('+*'):
        raise ValueError('Можно выбрать до 16 операций +1 и ×2.')
    result = run(a, b, cin, width, program)
    result['distinct'] = distinct(len(program))
    return result


def frames(a, b, cin, n, program, tape):
    depth = len(program)
    states = [PHASE[cin]]+[RECEIVER[int(op == '+')] for op in program]
    m = (2**(n+1)-1+depth).bit_length()
    words = [digit((a >> i) & 1, (b >> i) & 1) for i in range(n)]+[FLUSH]+['']*(m-n-1)
    needed = lengths(depth)
    for gate, word in ([(j, '') for j in range(depth, 0, -1)]+[(0, w) for w in words]):
        keys = [tape.frame(depth, gate, word)]
        digits, shifts, peaks = [], [], []
        before = states.copy()
        for i, s in enumerate(before):
            states[i], shift, emitted, peak = tape.send(keys[-1], s)
            keys.append(emitted)
            shifts.append(shift)
            peaks.append(peak)
            count = tape.nodes[emitted][2]
            # Before a gate the stream is a control command, not a number.
            bit = None if gate > i or count == 0 else count-needed[depth-i]
            if bit not in (0, 1, None):
                raise ArithmeticError('Unexpected intermediate frame')
            digits.append(bit)
        times = list(tape.times(keys[-1]))
        if decode(times) != digits[-1]:
            raise ArithmeticError('Incorrect marker')
        digits[-1] = decode(times)
        yield gate, keys, digits, times, shifts, peaks, before, states.copy()
    if states != ['2']*(depth+1):
        raise ArithmeticError('Unfinished carry')


def run(a, b, cin, n, program):
    if not isinstance(program, str) or set(program)-set('+*'):
        raise ValueError('Use + and *')
    tape = Tape()
    duration = count = 0
    bits = [[] for _ in range(len(program)+1)]
    rows = []
    for gate, keys, digits, times, _, _, before, after in frames(a, b, cin, n, program, tape):
        for seq, bit in zip(bits, digits):
            if bit is not None:
                seq.append(str(bit))
        rows.append(dict(index=len(rows), gate=gate, digits=digits,
                         events=[str(duration+v) for v in times], start=before, end=after))
        _, length, pulses_in = tape.nodes[keys[0]]
        count += pulses_in
        duration += length
    words = [''.join(reversed(seq)) for seq in bits]
    return dict(program=program, values=[str(int(w, 2)) for w in words], words=words,
                count=str(count), duration=str(duration), rows=rows, nodes=len(tape.nodes))


if __name__ == '__main__':
    print(audit())
    for name in [''.join(p) for p in product('+*', repeat=3)]+[program_for(13)]:
        result = run(0, 0, 0, 1, name)
        print(name, result['values'], result['count'], result['duration'])
