"""Compile reversible binary tape transitions into repeated cyclic-port cells."""
from itertools import permutations

from experiments.logic import branch
from experiments.logic import replay
from experiments.logic import tape

RELATIVE = (1, 2, 3, 0)
ABSOLUTE = (0, 3, 1, 2)
# C checks a flag, D handles carry, R crosses a flag on return, B crosses data.
COUNTER = (2, 7, 5, 0, 6, 3, 4, 1)
MOVES = (1, 1, -1, -1)


def stages(rule):
    """Factor a permutation of 2*q+b into swaps sharing one coordinate."""
    size = len(rule)
    if (not size or size % 2 or any(type(x) is not int for x in rule)
            or sorted(rule) != list(range(size))):
        raise ValueError('Expected a permutation of the state-bit pairs')
    current = list(range(size))
    result = []
    for i, b in enumerate(rule):
        a = current[i]
        if a == b:
            continue
        j = current.index(b)
        current[i], current[j] = b, a
        if a // 2 == b // 2 or a % 2 == b % 2:
            result.append((a, b))
        else:
            c = 2*(a//2) + b%2
            result.extend(((a, c), (c, b), (a, c)))
    return result


def splice(g, node, key, t, control, targets, *, write):
    """Swap two lanes if the controlling pulse is present at both crossings."""
    phase = t+int(write)
    split, join = node(control, phase), node(control, phase+3)
    for r, lane in enumerate(targets):
        prev, nxt = node(lane, t-1), node(lane, t+4)
        for j in range(t, t+4):
            del g[node(lane, j)]
        g[prev][1], g[nxt][0] = split, join
        solo, hit = key+f's{r}', key+f'h{r}'
        for path in (solo, hit):
            replay.wire(g, split, [path+'a', path+'b'], join)
        g[split].extend([hit+'a', prev, solo+'a'])
        g[join].extend([solo+'b', nxt, key+f'h{1-r}b'])


def sweep_neighbor(width, i, lane, heads, delta=1):
    """Fixed wires at the ends reflect the head and advance the pass."""
    if lane >= heads:
        return i, lane
    j = i + delta*(1 if lane//4 % 2 == 0 else -1)
    if 0 <= j < width:
        return j, lane
    return i, (lane+4*delta) % heads


def sweep_network(width, heads, lanes, gates, mute_read=None):
    """Build columns with four head lanes per pass (carry and scratch bits)."""
    stride = 8*len(gates)+2
    if type(width) is not int or width < 1:
        raise ValueError('Expected at least one column')
    g, edges, muted = {}, [], set()
    for i in range(width):
        def node(lane, t):
            shift, phase = divmod(t, stride)
            j, k = sweep_neighbor(width, i, lane, heads, shift) if shift else (i, lane)
            return f'{j}:{k}.{phase}'

        row = []
        for lane in range(lanes):
            for t in range(stride):
                g[node(lane, t)] = [node(lane, t-1), node(lane, t+1)]
            row.append((node(lane, -1), node(lane, 0)))
        edges.append(row)
        for k, (control, pairs) in enumerate(gates):
            t = 8*k+2
            if control == mute_read:
                muted.update((node(control, t), node(control, t+3)))
            for j, pair in enumerate(pairs):
                splice(g, node, f'{i}:g{k}.{j}.', t, control, pair, write=control < heads)
    return g, edges, muted


def network(n, rule, moves=(1, -1)):
    gates = stages(rule)
    m = len(moves)
    if n < 2 or len(rule) != 2*m or any(d not in (-1, 1) for d in moves):
        raise ValueError('Need at least two cells and one direction per state')
    stride = 8*max(1, len(gates))+2
    g, heads, bits = {}, [], []
    for i in range(n):
        def node(lane, t):
            shift, phase = divmod(t, stride)
            address = (i + shift*moves[lane]) % n if lane < m else i
            return f'{address}:{lane}.{phase}'

        row = []
        for lane in range(m+2):
            for t in range(stride):
                g[node(lane, t)] = [node(lane, t-1), node(lane, t+1)]
            row.append((node(lane, -1), node(lane, 0)))
        heads.append(row[:m])
        bits.append(row[m:])
        for index, (a, b) in enumerate(gates):
            t = 8*index+2
            if a % 2 == b % 2:
                targets, control = (a//2, b//2), m+a%2
            else:
                targets, control = (m, m+1), a//2
            splice(g, node, f'{i}:gate{index}.', t, control, targets, write=control < m)
    return dict(graph=g, heads=heads, bits=bits, starts=None, stride=stride)


def verify(n, rule, moves=(1, -1)):
    model = network(n, rule, moves)
    forward = branch.turn_table(model['graph'])
    reverse = branch.turn_table(model['graph'], reverse=True)
    total = 0
    for i in range(n):
        for value in range(1 << n):
            word = f'{value:0{n}b}'
            for q in range(len(moves)):
                initial = tape.encode(model, word, i, q)
                end = branch.run(forward, initial, model['stride'])[0]
                state, bit = divmod(rule[2*q+int(word[i])], 2)
                changed = word[:i]+str(bit)+word[i+1:]
                expected = tape.encode(model, changed, (i+moves[state]) % n, state)
                if end != expected or branch.run(reverse, end, model['stride'], reverse=True)[0] != initial:
                    raise ValueError((n, rule, word, i, q))
                total += 1
    return total


def counter_word(value, width):
    return ''.join('0'+b for b in f'{value:0{width}b}'[::-1])+'11'


def counter_cycle(width):
    """Run the actual network until the first return of all directed edges."""
    if width < 1:
        raise ValueError('Need a positive number of digits')
    n = 2*width+2
    model = network(n, COUNTER, MOVES)
    forward = branch.turn_table(model['graph'])
    start = tape.encode(model, counter_word(0, width), 0, 0)
    q, checkpoints = start, []
    for step in range(8*(1 << width)-6):
        if q[0] == start[0]:
            value = len(checkpoints)
            if q != tape.encode(model, counter_word(value, width), 0, 0):
                raise ValueError(('Wrong counter value', step, value))
            checkpoints.append(step)
        q = branch.run(forward, q, model['stride'])[0]
        if q == start:
            break
    if q != start or len(checkpoints) != 1 << width or step+1 != 8*(1 << width)-6:
        raise ValueError('Counter period mismatch')
    return checkpoints, step+1


if __name__ == '__main__':
    print(sum(verify(3, rule) for rule in permutations(range(4))))
    for width in range(1, 8):
        marks, period = counter_cycle(width)
        print(width, len(marks), period)
