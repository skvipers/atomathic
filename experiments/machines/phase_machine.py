"""R493–494, R499–501. Six-state programs in the 31128803 pair rule.

A command is a six-digit string. Character i gives the image of i. The
representation of a value is a single pulse at time i modulo six. Each
primitive begins and ends with the very same kind of signal. A program
requires a fresh tape. No controller is present between the instructions.
"""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

from experiments.paths import CERTIFICATES
from experiments.matter.formation import split
from experiments.signals.interval_code import verify_chunk
from experiments.matter.m_counter import block
from experiments.signals.read_bound import require

ID = '012345'
ZERO = '000000'
WIDTH, PERIODS, WEIGHT = 90, 13, 58
DELAY = 6*PERIODS
SLOTS = 4
WAIT = 12
LIBRARY = CERTIFICATES / 'phase_blocks.txt'
# The much smaller, variable-time demonstration uses only three generators.
BASIC = {
    '110101111001': (13,14,15,16,17,18),
    '1011200011011010111000100111001': (33,35,25,32,28,36),
    '101120000010101000100111001': (33,35,33,31,26,36),
}


def valid(f):
    return type(f) is str and len(f) == 6 and all(c in ID for c in f)


def phase(i):
    if type(i) is not int or i not in range(6):
        raise ValueError('Нужна фаза от 0 до 5.')
    return i


def compose(first, second):
    """Apply first, then second, in the order encountered by the pulse."""
    if not valid(first) or not valid(second):
        raise ValueError('Для каждого из шести входов нужен выход от 0 до 5.')
    return ''.join(second[int(c)] for c in first)


def pulse(i, n):
    if not 0 <= i < n:
        raise ValueError('Pulse outside the recorded interval')
    return '0'*i+'1'+'0'*(n-i-1)


@dataclass(frozen=True)
class Tile:
    function: str
    cells: str
    seed: str


@lru_cache(maxsize=1)
def library():
    rows = [Tile(*line.split()) for line in LIBRARY.read_text('ascii').splitlines()]
    result = {t.function:t for t in rows}
    require(len(rows) == len(result) == 73 and ID in result)
    return result


def generate(functions):
    """BFS on functions, with a shortest composition for every reachable map."""
    # bytes.translate replaces each of the six images in one step.
    actions = [(bytes.maketrans(ID.encode(), f.encode()), f) for f in functions]
    queue = [ID.encode()]
    paths = {queue[0]:()}
    for p in queue:
        for translation, name in actions:
            q = p.translate(translation)
            if q not in paths:
                paths[q] = paths[p]+(name,)
                queue.append(q)
    return {f.decode():path for f,path in paths.items()}


@lru_cache(maxsize=1)
def routes():
    return generate(library())


def compile_program(commands, slots=SLOTS):
    """Independent substitution per command. Use slots=None to omit padding."""
    if slots is not None and (type(slots) is not int or not 1 <= slots <= SLOTS):
        raise ValueError('Нужно от одного до четырёх мест для блоков.')
    result = []
    for f in commands:
        if not valid(f):
            raise ValueError('Команда должна состоять из шести цифр от 0 до 5.')
        path = routes()[f]
        if slots is None:
            result.extend(path)
        else:
            if len(path)>slots:
                raise ValueError('У этой команды больше блоков.')
            result.extend(path+(ID,)*(slots-len(path)))
    return tuple(result)


def horizontal(program, incoming):
    """A complete binary start. Earlier pairs prepare the farther tiles."""
    phase(incoming)
    fragments = [library()[c].seed for c in program]
    end = ''.join('0'+b for b in pulse(incoming,6))
    row = ''.join(reversed(fragments))+'00'*WAIT+end
    return row, len(row)//2-6


def diagonal(program):
    return ''.join(library()[c].cells for c in program)


def launch(program, incoming):
    """Real cell transitions at each tile. Only skip verified idle periods.

    Retain the actual six output bits as input for the next tile. No
    function lookup or reduction modulo six is used to pass the signal.
    """
    wire = pulse(phase(incoming),6)
    for c in program:
        cells = library()[c].cells
        final, h = block(cells, wire+'0'*DELAY)
        require(h[:DELAY] == '0'*DELAY)
        wire = h[DELAY:]
        require(wire.count('1') == 1 and set(wire) <= set('01'))
        yield wire.index('1'), final


def arrival(program, incoming):
    current = phase(incoming)
    steps = 0
    for current, _ in launch(program, current):
        steps += DELAY
    return steps+current


def direct(program, incoming):
    """Whole rectangle without skipping any zeros. Includes every seam."""
    n = len(program)*DELAY+6
    h = pulse(phase(incoming),n)
    histories = [h]
    remains = []
    for c in program:
        s,h = block(library()[c].cells,h)
        histories.append(h)
        remains.append(s)
    return histories, ''.join(remains)


def check_word(cells, expected, length):
    require(set(cells) <= set('012') and split(cells) is not None)
    require(block(cells,ZERO) == (cells,ZERO))
    for i, t in enumerate(expected):
        final,y = block(cells,pulse(i,length))
        require(y == pulse(t,length))
        # No later echoes, even if the next tile is left running forever.
        require(block(final,ZERO) == (final,ZERO))


def basics():
    generators = []
    for w, times in BASIC.items():
        check_word(w, times, 90)
        generators.append(''.join(str(t%6) for t in times))
    group = generate(generators[:2])
    monoid = generate(generators)
    require(len(group) == 720 and len(monoid) == 6**6)
    return tuple(generators), max(map(len,group.values())), max(map(len,monoid.values()))


@lru_cache(maxsize=1)
def certificate():
    """Recheck the file, the two open ends and the entire composition graph."""
    for f,tile in library().items():
        require(valid(f) and len(tile.cells)==WIDTH)
        require(set(tile.seed) <= set('01') and tile.seed.count('1')==WEIGHT)
        verify_chunk(tile.seed, tile.cells, WAIT)
        check_word(tile.cells,[DELAY+int(c) for c in f], DELAY+6)
    paths = routes()
    require(len(paths)==6**6)
    for f,path in paths.items():
        require(valid(f) and len(path) <= SLOTS)
        if path:
            # Together with the identity this checks each synthesis step
            # using ordinary index composition, independent of translate().
            parent = ''.join(str(i) for i in range(6))
            for g in path:
                parent = ''.join(g[int(i)] for i in parent)
            require(parent==f)
        else:
            require(f == ID)
    counts = Counter(map(len, paths.values()))
    require(counts == {0:1,1:72,2:4337,3:38572,4:3674})
    return tuple(counts[i] for i in range(SLOTS+1))


def instructions(mode, left='', right='', custom='', linked=False):
    """Compile each input symbol independently. Return labels and maps."""
    if type(mode) is not str or mode not in ('binary','compare','layers','custom'):
        raise ValueError('Выберите режим передачи.')
    if type(linked) is not bool:
        raise ValueError('Некорректный выбор связи.')
    if mode=='custom':
        if type(custom) is not str or len(custom)>160:
            raise ValueError('Некорректный список команд.')
        codes = custom.split()
        if not 1<=len(codes)<=12 or not all(map(valid,codes)):
            raise ValueError('Задайте от одной до двенадцати команд по шесть цифр 0–5.')
        return [(f,f) for f in codes]
    for word in ((left,) if mode=='binary' else (left,right)):
        if type(word) is not str or not 1<=len(word)<=12 or set(word)-set('01'):
            raise ValueError('Нужно от одного до двенадцати двоичных разрядов.')
    if mode=='binary':
        return [(c,'024024' if c=='0' else '135135') for c in left]
    n = max(len(left),len(right))
    items = []
    for a,b in zip(left.zfill(n),right.zfill(n)):
        if mode=='compare':
            table = {'00':ID,'11':ID,'01':'112345','10':'212345'}[a+b]
        else:
            # +3 flips parity only. +4 increases the ternary residue only.
            table = ''.join(str((i+3*int(a)+4*int(b)*(1+int(linked)*(i%2)))%6)
                            for i in range(6))
        items.append((a+b,table))
    return items


def experiment(mode='binary',left='101101',right='101011',custom='',linked=False,initial=0):
    phase(initial)
    if mode in ('binary','compare') and initial:
        raise ValueError('Для чтения двоичных чисел нужна начальная фаза 0.')
    pieces = instructions(mode,left,right,custom,linked)
    program = compile_program(f for _,f in pieces)
    pulse_times = [initial]
    for j,(out,_) in enumerate(launch(program,initial),1):
        pulse_times.append(j*DELAY+out)
    first = initial
    steps = []
    for j,(name,f) in enumerate(pieces):
        i = j*SLOTS
        t = pulse_times[i+SLOTS]
        require(t == (i+SLOTS)*DELAY+int(f[first]))
        steps.append(dict(name=name,table=f,tiles=program[i:i+SLOTS],
                          incoming=first,outgoing=t%6,time=t))
        first = t%6
    row,epoch = horizontal(program,initial)
    return dict(mode=mode,initial=initial,steps=steps,times=pulse_times,epoch=epoch,
                seed=row,delay=SLOTS*DELAY,linked=linked,final=first)


if __name__ == '__main__':
    print('Three generators', basics())
    print('Number of maps by shortest path', certificate())
    for f in ('123450', '024024', '543210', '001122', '111111'):
        print(f, compile_program([f]), [arrival(compile_program([f]),i) for i in range(6)])
