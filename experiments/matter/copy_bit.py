"""R292–295. Copy a phase bit into a second pair of M, then read both."""
from experiments.matter.collective import pair, split
from experiments.matter.inverter import sweep
from experiments.matter.phase_bit import PROBE

# Each block restores the source phase and keeps its bit. Their outputs
# differ between the two histories. No bit-dependent choice of input.
E = '000001000101000010010'
B = '0110000110000000'
J = '0100010010011001110010010'
I = '0001110000010010010010010'
COPY = E + B*3 + E
READ_BOTH = PROBE*2 + J + PROBE + I
SUPPORT = '0'*12 + '001100101001'
GAP = 64


def code(word):
    """Recognize the two stored phase differences at distance four."""
    nodes = split(word)
    if nodes and len(nodes) == 2:
        (a, i), (b, j) = nodes
        delta = (j-i) % 6
        if b-a == 4 and delta in (0, 1):
            return delta
    return None


def trial(bit, mode='auto', reads=0, cut=False):
    if (type(bit) is not int or bit not in (0, 1) or type(cut) is not bool
            or mode not in ('auto', 'support', 'bare')
            or type(reads) is not int or not 0 <= reads <= 2
            or (reads and (cut or mode != 'auto'))):
        raise ValueError('Проверьте режим копирования, связь и число чтений.')
    if mode == 'auto':
        inputs = COPY + READ_BOTH*reads
        target = pair(0, 4, 0)
    else:
        inputs = PROBE.ljust(len(SUPPORT), '0')
        target = pair(3, 4, 3)
    support = SUPPORT if mode == 'support' else '0'*len(inputs)
    return run_pair(pair(0, 4, bit), target, inputs, GAP, support, cut)


def run_pair(source, target, inputs, gap, support=None, cut=False):
    """Keep offsets through the entire program, including command boundaries."""
    if support is None:
        support = '0'*len(inputs)
    left, right = [source], [target]
    sent = received = output = ''
    for pulse, ref in zip(inputs, support, strict=True):
        source, x = sweep(source, int(pulse))
        if len(source) >= gap:
            raise ArithmeticError('No free cut between the pairs')
        if x and ref == '1':
            raise ArithmeticError('Two pulses in one slot')
        incoming = int(ref) if cut else x + int(ref)
        target, y = sweep(target, incoming)
        sent += str(x)
        received += str(incoming)
        output += str(y)
        left.append(source)
        right.append(target)
    return dict(inputs=inputs, support=support, sent=sent, received=received,
                output=output, source=left, target=right,
                source_bits=[code(s) for s in left], target_bits=[code(s) for s in right])


def experiment(mode='auto', reads=0, cut=False):
    runs = [trial(i, mode, reads, cut) for i in (0, 1)]
    return dict(runs=runs, gap=GAP, copy_end=len(COPY) if mode=='auto' else len(SUPPORT),
                read_length=len(READ_BOTH))


if __name__ == '__main__':
    for kind, count in (('bare', 0), ('support', 0), ('auto', 2)):
        for b in (0, 1):
            r = trial(b, kind, count)
            print(kind, b, split(r['source'][-1]), split(r['target'][-1]),
                  [i for i, x in enumerate(r['output']) if x=='1'])
