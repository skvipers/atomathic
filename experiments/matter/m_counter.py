"""R343–350. A counter formed by touching copies of one travelling group."""
from experiments.matter.formation import settle
from experiments.matter.inverter import sweep
from experiments.matter.run_bound import column

A = '2121'
BASE = 7  # x=0,5 give one M in form A on this diagonal
PLUS = '100000100000000000'
MINUS = '011000001010010000'
READ = '011010000001011001001001100000'
EVEN_MINUS = '011010000000011000101000'
EVEN_READ = '011000001001010001000101010000000000'
SHORT = {'+': PLUS, '-': MINUS, '?': READ}
EVEN = {'+': PLUS, '-': EVEN_MINUS, '?': EVEN_READ}


def block(cells, history):
    """Output state and complete incoming history for the next column."""
    state = []
    for c in cells:
        z, history = column(int(c), history)
        state.append(str(z))
    return ''.join(state), history


def _check(ok):
    if not ok:
        raise ArithmeticError('Invalid counter certificate')


def verify_word(word, delta, shifts, marker):
    """Exact induction on m. By the fourth block the history is stationary."""
    h = word
    head = ''
    for m in range(1, 5):
        before = h
        tile, h = block(A, h)
        head += tile
        tail, y = block('0'*(len(word)+1), h)
        shift = shifts[int(m > 1)]
        target = '0'*shift + A*max(1, m+delta)
        outputs = (marker,) if marker is not None and m > 1 else ()
        _check((head+tail).rstrip('0') == target)
        _check(set(y) <= set('01') and tuple(i for i,b in enumerate(y) if b == '1') == outputs)
        if m == 4:
            # Adding a tile at offset 12 inserts it inside the periodic region
            # or exactly at its right edge. All subsequent tiles see the same h.
            _check(h == before and shift <= 12 <= shift+4*(3+delta))
            _check(tile == target[12:16])
    return len(word)


def audit():
    return {
        '+': verify_word(PLUS, 1, (1, 1), None),
        '-': verify_word(MINUS, -1, (5, 6), 13),
        '?': verify_word(READ, 0, (8, 7), 13),
        'even-': verify_word(EVEN_MINUS, -1, (6, 6), 19),
        'even?': verify_word(EVEN_READ, 0, (7, 7), 13),
    }


def growth_certificate():
    # The first pulse plus a multiple of six silent steps after the first six.
    # B_m = 01 A^(m-1) 21. Extra six steps preserve both A^m and B_m.
    h = '100000'
    edge, w = block(A, h)
    _check((edge, w) == ('0121', '210210'))
    _check(block(A, w) == (A, w))
    _check(block('0000000', w) == ('0000000', '000000'))
    _check(block(A, '000000') == (A, '000000'))
    for pulse, first, insert, tail in [
        ('000000', '01', A, '21'),
        ('100000000000', '02', '1212', '1212121'),
    ]:
        left, wave = block('01', pulse)
        _check(left == first and block(A, wave) == (insert, wave))
        right, out = block('21'+'0'*13, wave)
        _check(right.rstrip('0') == tail and not out.strip('0'))
    # A shorter second interval of six does not give a new free chain.
    _check(block(A, '100000100000')[0] == '0212')
    return True


def value(state):
    shape = state.lstrip('0')
    m, rest = divmod(len(shape), 4)
    if not m or rest or shape != A*m:
        raise ArithmeticError('Not a synchronized M counter')
    return m-1


def run(program, initial=0, balanced=False, capture=False):
    """The local rule supplies all state updates. No feedback from decoded n."""
    commands = EVEN if balanced else SHORT
    if type(initial) is not int or initial < 0 or set(program)-set(commands):
        raise ValueError('Expected a nonnegative initial value and +, -, ?')
    state = A
    t = 0
    rows, inputs, outputs = [], [], []
    tape = [state] if capture else []
    for i, op in enumerate('+'*initial+program, -initial):
        start = t
        events = []
        for b in commands[op]:
            if b == '1':
                inputs.append(t)
            state, y = sweep(state, int(b))
            if y:
                events.append(t-start)
                outputs.append(t)
            t += 1
            if capture:
                tape.append(state)
        rows.append(dict(index=i, op=op, start=start, end=t, events=events,
                         value=value(state), shift=len(state)-len(state.lstrip('0'))))
    return dict(rows=rows, inputs=inputs, outputs=outputs, duration=t,
                state=state, value=value(state), tape=tape)


def horizontal_seed(inputs):
    """Binary horizontal seed from the signal schedule alone."""
    pos = [0, 5]+[2*(BASE+t)+1 for t in inputs]
    row = ['0']*(max(pos)+1)
    for x in pos:
        row[x] = '1'
    return ''.join(row)


def verdict(text, rows):
    """Finite control. Only pulses are read, never the number of M."""
    for i, c in enumerate(text):
        if c == ')' and not rows[i]['events']:
            return False, i
    if rows[-1]['events']:
        return False, len(text)
    return True, None


def brackets(text, balanced=False, capture=False):
    if set(text)-set('()'):
        raise ValueError('Допустимы только круглые скобки.')
    program = text.replace('(', '+').replace(')', '-')+'?'
    data = run(program, balanced=balanced, capture=capture)
    data['accepted'], data['error'] = verdict(text, data['rows'])
    return data


def divide(m):
    """R350. The two-pulse destructive readout, simulated to the first free row."""
    if type(m) is not int or m < 1:
        raise ValueError('Expected at least one group')
    s = A*m
    for bit in '00011':
        s, y = sweep(s, int(bit))
        _check(not y)
    t, _, (nodes, units), late = settle(s)
    _check(not units)
    return t+5, nodes, tuple(5+i for i in late)


def division_certificate():
    z = '000000'
    _check(block(A, '00011') == ('0200', '00000'))
    _check(block(A, '00000') == ('2020', '00000'))
    _check(block('0200', z) == ('0200', '000211'))
    _check(block('2020', '000211') == ('0000', '000111'))
    _check(block('2020', '000111') == ('0000', '000011'))
    _check(block('2020', '000011') == ('0200', z))
    _check(block('2020', z) == ('2020', z))
    _check(block('0000000', '000211') == ('0000000', z))
    for w in ('000111', '000011'):
        _check(block('0000000', w) == ('0000000', w))
    return True


def experiment(mode='brackets', text='(()())', initial=0, balanced=False):
    if (type(text) is not str or len(text)>32 or type(balanced) is not bool
            or type(initial) is not int or not 0 <= initial <= 12):
        raise ValueError('До 32 команд и начальное число от 0 до 12.')
    if mode == 'brackets' and not initial:
        d = brackets(text, balanced, True)
    elif mode == 'counter' and not set(text)-set('+-?'):
        d = run(text, initial, balanced, True)
    else:
        raise ValueError('Выберите скобки или программу из +, − и ?.')
    d['seed'] = horizontal_seed(d['inputs'])
    return d


if __name__ == '__main__':
    print(audit(), growth_certificate(), division_certificate())
    for example in ('', '(()())', '())(', '(())('):
        d = brackets(example)
        print(example, d['outputs'], d['accepted'], d['error'])
