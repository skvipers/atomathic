"""R361–365. Binary memory made by an optimal seed, read by incoming pulses."""
from itertools import product

from experiments.matter.formation import BLOCKS, classify
from experiments.matter.inverter import sweep
from experiments.matter.m_counter import block
from experiments.matter.mass_bound import read_phases, write_bits


def _check(ok):
    if not ok:
        raise ArithmeticError('Phase memory certificate failed')


def prepare(bits):
    """Wait for full assembly, using an a priori upper bound independent of data."""
    seed = write_bits(bits)
    n = len(seed)//2
    from experiments.matter.formation import prepare as initial
    s, emitted = initial(seed)
    _check(not emitted)
    delay = 12*len(bits)+12
    for _ in range(delay):
        s, out = sweep(s, 0)
        _check(not out)
    return seed, n+delay, s.lstrip('0')


def symbols(state):
    if set(state[::2])-set('02') or set(state[1::2])-{'0'}:
        raise ValueError('Expected pairs 20 and 00')
    return state[::2].replace('2', '1').strip('0')


def flip(s):
    """Three free steps on pair symbols 0=00, 1=20."""
    a = list(s+'0')
    j = 0
    while j < len(a):
        if a[j] == '1':
            a[j+1] = '01'[a[j+1] == '0']
            j += 2
        else:
            j += 1
    return ''.join(a).strip('0')


def erase(s):
    """One unit followed by five empty steps."""
    return s.replace('1', '0', 1).strip('0')


def tile_certificate():
    transitions = {
        '000': ('00', '000', '20', '021'),
        '021': ('20', '000', '00', '000'),
        '100': ('00', '100', '00', '000'),
        '000000': ('00', '000000', '20', '021021'),
        '021021': ('00', '000000', '20', '000000'),
        '100000': ('00', '100000', '00', '000000'),
    }
    for w, expected in transitions.items():
        _check(block('00', w)+block('20', w) == expected)
    return len(transitions)


def measure(state, orientation, drop, capture=False):
    """One fresh copy. Only a timestamp at the output is exposed to the decoder."""
    if orientation not in (0, 1) or type(drop) is not int or drop < 0:
        raise ValueError('Expected orientation 0 or 1 and nonnegative pulse count')
    s = state
    times = []
    switch = 3*orientation+6*drop+3
    # The upper bound protects the simulator. The decoder uses no size data.
    for i in range(switch+6*(len(state)+2)):
        if i < switch:
            pulse = i >= 3*orientation and i < switch-3 and i % 6 == 3*orientation
        else:
            pulse = (i-switch) % 6 == 0
        if pulse:
            times.append(i)
        s, b = sweep(s, int(pulse))
        if b:
            if i < switch:
                raise ValueError('The preparation train exhausted the sample')
            _check((i-switch) % 6 == 0 and not s)
            count = (i-switch)//6
            if capture:
                return dict(orientation=orientation, drop=drop, switch=switch,
                            pulses=times, response=i, count=count)
            return count
    raise ArithmeticError('No response')


def decode(ask):
    """Adaptive reconstruction. No access to the initial state, length or clock."""
    # ask(p,j) = number of units absorbed in the opposite orientation
    # after removing j ones in orientation p.
    capacities = [ask(1, 0), ask(0, 0)]
    m, rem = divmod(sum(capacities), 3)
    _check(not rem and m > 0 and all(m <= a <= 2*m for a in capacities))
    if m == 1:
        _check(capacities == [1, 2])
        return ''
    # Last two bits coincide. Ensure the working word ends with 00.
    z = ask(0, capacities[0]-2)
    _check(z in (1, 4))
    p = int(z == 1)
    word, used, remaining = [], 0, capacities[1-p]
    for _ in range(m-2):
        delta = remaining-ask(p, used+2)
        _check(delta in (1, 4))
        bit = int(delta == 1)
        word.append(3*(bit ^ p))
        used += 1+bit
        remaining -= 2-bit
    _check(used+2 == capacities[p] and remaining == 4)
    return read_phases(word+[3*p, 3*p], elapsed=0)


def read(state):
    observations = {}

    def ask(p, j):
        if (p, j) not in observations:
            observations[p, j] = measure(state, p, j, True)
        return observations[p, j]['count']

    return decode(ask), list(observations.values())


def horizontal(seed, epoch, times):
    row = list(seed.ljust(2*(epoch+times[-1]+1), '0'))
    for t in times:
        row[2*(epoch+t)+1] = '1'
    return ''.join(row)


def phase_words(m):
    if m == 1:
        yield '0'
    else:
        for w in map(''.join, product('01', repeat=m-1)):
            yield w+w[-1]


def cells(word):
    return ''.join(BLOCKS[3*int(b)] for b in word).rstrip('0')


def collision_certificate():
    """R363. No strategy on the three-step lattice can read one copy at m=4."""
    counts = []
    for choices in product((0, 1), repeat=4):
        seen = set()
        for word in phase_words(4):
            s = symbols(cells(word))
            for change in choices:
                if change:
                    s = flip(s)
                _check(bool(s))
                s = erase(s)
            seen.add(s)
        counts.append(len(seen))
    _check(max(counts) < 8)
    return max(counts)


def response(state, command):
    """Observe exactly len(command) steps. No post-selection on hidden state."""
    out = []
    for b in command:
        state, y = sweep(state, int(b))
        out.append(str(y))
    return ''.join(out)


if __name__ == '__main__':
    print(tile_certificate(), collision_certificate())
    for message in ('', '1', '001', '101101', '00011100101110'):
        _, _, state = prepare(message)
        decoded, queries = read(state)
        print(message, decoded, len(queries))
