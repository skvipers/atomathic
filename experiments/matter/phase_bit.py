"""R284–286, R289–290. Write, read and reset a phase bit on the open tape."""
from experiments.matter.collective import pair, split
from experiments.matter.inverter import sweep

START = pair(5, 4, 0)
WRITE = ('111001000000001', '11100000101')
READ = '101000011001111001'
HOLD = 24
PROBE = '000001100010'
# Any common phase -> a single 2 or 1 -> the corresponding pair at phase 0.
ALIGN = ('110010010001010100000001100011001010000'
         '001000110010010010010')


def repeated(bit, reads, wait=0, phase=None):
    """Write once. With unknown timing, align after the specified phase offset."""
    if type(bit) is not int or bit not in (0, 1) or type(wait) is not int or wait < 0:
        raise ValueError('Нужны бит и целое число периодов ожидания.')
    if type(reads) is not int or reads < 0:
        raise ValueError('Нужно целое неотрицательное число чтений.')
    prefix = WRITE[bit].ljust(HOLD + 6*wait, '0')
    if phase is not None:
        if type(phase) is not int or not 0 <= phase < 6:
            raise ValueError('Общая фаза должна лежать в диапазоне 0–5.')
        prefix += '0'*phase + ALIGN
    return prefix + PROBE*reads


def packet(bit, wait=0, reads=0):
    """Write, optionally query, then destructively read and reset the pair."""
    return repeated(bit, reads, wait) + '000' + READ + '000000'


def trace(inputs):
    state = START
    rows = []
    output = ''
    for b in inputs:
        rows.append(state)
        state, out = sweep(state, int(b))
        output += str(out)
    rows.append(state)
    return dict(inputs=inputs, output=output, rows=rows,
                nodes=[split(word) for word in rows])


def experiment(mode='memory', wait=0, reads=3, phase=0):
    if (mode not in ('memory', 'sync', 'repeat', 'align')
            or type(wait) is not int or not 0 <= wait <= 10
            or type(reads) is not int or not 1 <= reads <= 6
            or type(phase) is not int or not 0 <= phase < 6):
        raise ValueError('Проверьте режим, паузу, число чтений и фазу.')
    if mode in ('repeat', 'align'):
        offset = phase if mode == 'align' else None
        inputs = [repeated(bit, reads, wait, offset) for bit in (0, 1)]
        start = len(inputs[0]) - reads*len(PROBE)
        return dict(mode=mode, runs=[trace(s) for s in inputs], start=start,
                    period=len(PROBE), alignment=len(ALIGN) if offset is not None else 0)
    if mode == 'memory':
        inputs = [packet(bit, wait) for bit in (0, 1)]
    else:
        inputs = [s.ljust(12, '0') for s in ('111', '110001')]
    return dict(mode=mode, runs=[trace(s) for s in inputs])
