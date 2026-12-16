"""R543, R547–552. Universal erasure in the 31128803 pair rule.

PULSE decreases the integer B on every nonempty free train. PREP+PULSE
decreases it on every nonempty finite ternary word. Nothing is assumed
about the outgoing bits. They can still carry information.
"""
from collections import deque
from functools import lru_cache

from experiments.matter.formation import BLOCKS, audit, energy, potential, prepare
from experiments.signals.interval_code import verify_chunk
from experiments.matter.inverter import frames, sweep
from experiments.matter.m_counter import block
from experiments.signals.read_bound import require
from experiments.matter.run_bound import ZERO, column, weights

PULSE = '11011011101011011'
PERIOD = ZERO+PULSE


def proof(free=False):
    """Finite spatial graph of the temporal histories still able to fail.

    V is B(after) - B(before) summed over the scanned columns. A terminal
    binary history can be continued by empty space at zero extra cost.
    For nonterminals V + sum(E) is nonincreasing under every extension.
    Thus all branches pruned below have final V < 0, even for arbitrarily
    long suffixes. The returned table is reverified after convergence.
    """
    W,H = weights(),potential()
    packet = PULSE if free else PERIOD
    alphabet = ('1',)+BLOCKS if free else ('1','2')
    root = packet+ZERO

    @lru_cache(None)
    def symbol(h,c):
        final,y = column(int(c),h)
        value = -H[h[-6:],y[-6:],final]
        if not free:
            first,_ = column(int(c),h[:6])
            value += H[h[:6],y[:6],first]
        return y,value

    @lru_cache(None)
    def credit(h):
        return sum(W[int(h[j:j+7],3)] for j in range(len(packet)))

    def edge(h,tile):
        y = h
        change = -int(free and tile!='0')
        for c in tile:
            y,v = symbol(y,c)
            change += v
        # The free case has an extra idle period before the recorded input.
        # Windows beginning in that period have zero E at both tile edges.
        require(credit(h)>=change+credit(y))
        return y,change

    bound = {}
    pending = deque()

    def extend(h,value,choices):
        for tile in choices:
            y,change = edge(h,tile)
            z = value+change
            if z+credit(y)<0:
                continue
            if y not in bound or z>bound[y]:
                bound[y] = z
                pending.append(y)

    # Strip initial zeros. The empty tape must not enter this graph.
    extend(root,0,alphabet)
    while pending:
        h = pending.popleft()
        extend(h,bound[h],('0',)+alphabet)

    def verify(h,v,choices):
        for tile in choices:
            y,change = edge(h,tile)
            z = v+change
            if z+credit(y)>=0:
                require(y in bound and z<=bound[y], 'Missing reachable continuation')

    verify(root,0,alphabet)
    for h,v in bound.items():
        require('2' in h or v<0, 'Nondecreasing terminal energy')
        verify(h,v,('0',)+alphabet)
    credit.cache_clear()
    symbol.cache_clear()
    return len(bound)


@lru_cache(maxsize=1)
def certificate():
    audit()
    return proof(True),proof(False)


def fire(s, bits):
    out = []
    for c in bits:
        s,y = sweep(s,int(c))
        out.append(str(y))
    return s,''.join(out)


def erase(s, repetitions=None):
    """Send a fixed stream. Use any common upper bound on B for a collection."""
    if type(s) is not str or set(s)-set('012'):
        raise ValueError('Ожидается конечное слово из 0, 1, 2.')
    s = s.rstrip('0')
    initial = energy(s)
    if repetitions is None:
        repetitions = initial
    if type(repetitions) is not int or repetitions<initial:
        raise ValueError('Нужно не меньше периодов, чем начальное значение B.')
    out = []
    for _ in range(repetitions):
        before = energy(s)
        s,y = fire(s,PERIOD)
        require(energy(s)<=max(0,before-1))
        out.append(y)
    require(not s)
    return ''.join(out)


def horizontal(seed, repetitions=None):
    """Append the entire eraser to any even horizontal ternary seed.

    The default number of periods depends only on the length of the
    original seed. Return the row, a guaranteed free frame and all escaped u.
    """
    if type(seed) is not str or len(seed)%2 or set(seed)-set('012'):
        raise ValueError('Нужна строка из 0, 1, 2 чётной длины.')
    s,early = prepare(seed)
    if repetitions is None:
        repetitions = len(seed)
    out = erase(s,repetitions)
    row = seed+''.join('0'+b for b in PERIOD*repetitions)
    t = len(seed)//2
    # The last right-moving site may lie beyond v=0 if the state expands.
    # After processing the last pair, v <= t+len(out) suffices globally.
    h = len(row)
    events = early+[t+i for i,b in enumerate(out) if b=='1']
    return row,h,events


def check_frame(seed, repetitions=None):
    row,h,events = horizontal(seed,repetitions)
    for image in frames(row,h):
        pass
    require(image=={2*u+1-h:1 for u in events})
    return len(events)


def deadline(b):
    """Worst-case time under PERIOD repeated from its first symbol."""
    if type(b) is not int or b<0:
        raise ValueError('Ожидается неотрицательное целое значение B.')
    return (0,15)[b] if b<2 else 23*b-10


def last_steps(b):
    """No word of initial B<=b can survive the stated finite prefix."""
    require(b in (1,2))
    H = potential()
    # Lower bound on energy in an unseen suffix from each six-bit history.
    vertices = [ZERO]
    d = {ZERO:0}
    edges = []
    for h in vertices:
        for c in range(3):
            a,x = column(c,h)
            edges.append((h,x,-H[h,x,a]))
            if x not in d:
                d[x] = 0
                vertices.append(x)
    for _ in vertices:
        for h,x,v in edges:
            d[h] = min(d[h],v+d[x])
    require(all(d[h]<=v+d[x] for h,x,v in edges) and max(d.values())<=0)
    root = (PERIOD*b)[:deadline(b)],0,False
    queue = [root]
    seen = {root}
    for h,score,alive in queue:
        for c in range(3):
            final,y = column(c,h)
            early,_ = column(c,h[:6])
            v = score-H[h[:6],y[:6],early]
            if v+d[y[:6]]>b:
                continue
            remains = alive or final!=0
            require(not (remains and v<=b and '2' not in y))
            key = y,v,remains
            if key not in seen:
                queue.append(key)
                seen.add(key)
    return len(seen)


PITCH = 18
C = '2202'
# Marker, phase of fresh M -> offset from fresh M, new marker
LINK = {
    (C,1):(9,'1'), ('1',2):(8,C),
    (C,2):(5,'2000'), ('2000',4):(9,C),
}


def record(bits):
    """The first molecular phase is 5. Each bit selects two more phases."""
    if type(bits) is not str or set(bits)-set('01'):
        raise ValueError('Нужна двоичная строка.')
    result = [5]
    for c in bits:
        for p in ((1,2) if c=='0' else (2,4)):
            result.append((p+len(result)-1)%6)
    return result


def tile(p, offset=5):
    return ('0'*offset+BLOCKS[p]).ljust(PITCH,'0')


def pair_seed(p, offset=5):
    """A phase on a chunk of 36 horizontal cells. Weight exactly two."""
    return ''.join('1' if j in (34-2*offset,35-2*p) else '0' for j in range(36))


def slow(b):
    """A tape realizing the worst case for every B."""
    deadline(b)
    if b<2:
        return '21' if b else ''
    phases = record('0'*((b-1)//2))
    if b%2==0:
        phases = [2]+[(p+1)%6 for p in phases[1:]]
        # The leading marker is an isolated unit. The next fresh M needs
        # phase 2 at t=0. All later transitions start one period later.
        return '000001'.ljust(PITCH,'0')+''.join(tile(p) for p in phases)
    return ''.join(tile(p) for p in phases)


def layout(bits):
    phases = record(bits)
    # Compensate for one column of drift. The two paths meet in exactly
    # the same state and position after each pair of periods.
    offsets = [5]
    for b in bits:
        offsets.extend((5,6 if b=='0' else 5))
    return list(zip(phases,offsets))


def message(bits):
    phases = layout(bits)
    memory = ''.join(pair_seed(p,j) for p,j in reversed(phases))
    query = PERIOD*(len(phases)-1)+PERIOD[:13]
    row = memory+''.join('0'+c for c in query)
    return row,len(memory)//2,len(query)


def silent_check(bits):
    """Entire binary row, independent horizontal simulator and diagonal cuts."""
    row,u,n = message(bits)
    w = ''.join(tile(p,j) for p,j in layout(bits))
    require(prepare(row[:2*u])==(w.rstrip('0'),[]))
    require(prepare(row)==('',[]))
    require(n==deadline(2*len(bits)+1) if bits else n==13)
    # The last C may still have a pair in flight beyond the last
    # prepared column. A diagonal cut is not a horizontal frame.
    h = u+n+(2 if bits else -7)
    for t,frame in enumerate(frames(row,h)):
        require(bool(frame)==(t<h))
    return h


def extremal():
    for p in range(6):
        for offset in (5,6):
            verify_chunk(pair_seed(p,offset),tile(p,offset),0)
        require(block(BLOCKS[p],'0'*23)==(BLOCKS[(p-1)%6],'0'*23))
    # At the first step the marker starts at offset 0. Later its location
    # is either 5, 8 or 9. The rest of the fresh tile is empty after it.
    for (a,p),(off,b) in LINK.items():
        for start in range(10):
            data = '0'*start+a
            w = data.ljust(PITCH,'0')+BLOCKS[p].ljust(PITCH,'0')
            target = ('0'*(PITCH+off)+b).ljust(2*PITCH,'0')
            require(block(w,PERIOD)==(target,'0'*23))
    for start in (5,14):
        for a,b,off in ((1,3,6),(2,5,5)):
            macro = tile(5,start)+tile(a)+tile(b,off)
            require(block(macro,PERIOD*2)==('0'*50+C,'0'*46))
    for w,t in ((C,13),('21',15)):
        require(fire(w,PERIOD[:t-1])[0])
        require(fire(w,PERIOD[:t])==('','0'*t))
    return last_steps(1),last_steps(2)


if __name__ == '__main__':
    print('Reachable histories, free and unrestricted',certificate())
    print('Final period graphs',extremal())
    print('One pass', PERIOD, len(PERIOD), PERIOD.count('1'))
    for seed in ('111000','21210012','200222','22001010'):
        print(seed,check_frame(seed))
    print('Silent erasure, final frame',silent_check('101101'))
