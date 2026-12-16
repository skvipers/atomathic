"""R525, R527–528. Why a finite free device cannot pass pulses forever."""
from experiments.matter import collective
from experiments.matter.formation import BLOCKS, audit, energy, settle, split
from experiments.matter.inverter import sweep
from experiments.signals.read_bound import require
from experiments.matter.run_bound import ZERO, build_potential, column, weights

# Start from three touching molecules. Wait until free after each pulse.
# Then count the extra quiet steps before the next incident pulse.
THREE = '200021212210'
PAUSES = (4,4,3,5)


def prefix_loss(w, table, H):
    """Sum the nonnegative local losses on just the leading tile.

    Free evolution first runs six steps, so the state at the instant
    of the pulse is exactly w. All later losses are nonnegative too.
    """
    x = ZERO+'1'+'0'*17
    total = 0
    for ch in w:
        c = int(ch)
        early, _ = column(c,x[:6])
        late, y = column(c,x)
        loss = H[x[-6:],y[-6:],late]-H[x[:6],y[:6],early]
        for j in range(len(x)-6):
            loss += table[int(x[j:j+7],3)]-table[int(y[j:j+7],3)]
        require(loss>=0)
        total += loss
        x = y
    return total


def transmit(s):
    """Fire once and wait for the full outgoing signal and free residue."""
    require(split(s) is not None)
    a,early = sweep(s,1)
    t,w,_,late = settle(a)
    out = ([0] if early else [])+[i+1 for i in late]
    return w.lstrip('0'),1+t,tuple(out)


def series(s=THREE, pauses=PAUSES):
    """Log the experiment in absolute u coordinates, including all delays."""
    u = 0
    log = []
    for gap in pauses:
        require(type(gap) is int and gap>=0)
        for _ in range(gap%6):
            s,b = sweep(s,0)
            require(not b)
        u += gap
        initial = s
        s,steps,out = transmit(initial)
        require(len(out)==1 and s)
        log.append((u,u+out[0],initial,s))
        u += steps
    return log


def certificate():
    audit()  # Includes all local inequalities of R278, and B on free trains.
    table = weights()
    H,_ = build_potential(table)
    tiles = ('1',)+BLOCKS
    losses = tuple(prefix_loss(w,table,H) for w in tiles)
    require(losses==(1,2,1,1,1,0,1))
    # In the unique neutral case, the first two cells become 01 forever.
    require(sweep('21',1)==('01',0) and sweep('01',0)==('01',0))
    for w in tiles:
        require(energy(w)==1 and not transmit(w)[2])
    require([energy(w) for _,_,_,w in series()]==[3,2,2,1])
    return losses


def mixed_certificate():
    """R532. Arbitrary binary packets and free trains, including unit cells."""
    result = collective.verify(include_units=True)
    require(result['increment']==10)
    # A leading isolated unit cannot belong to a neutral reaction. Any
    # finite input must get back to a silent time window in this column.
    neutral = collective.neutral_columns()
    first = neutral['1',ZERO+'1'][0]
    queue = [(first,ZERO[1:]+'1')]
    for c,x in queue:
        require(x!=ZERO)
        for b in '01':
            t = neutral.get((c,x+b))
            if t:
                nxt = (t[0],x[1:]+b)
                if nxt not in queue:
                    queue.append(nxt)
    # Bound the sum of P on every finite quiet tape via right-to-left
    # insertion of a tile. The next five symbols determine all new terms.
    _,p,_ = collective.read_certificate('mixed_weights.txt')
    vertices = ['00000']
    edges = []
    for right in vertices:
        for tile in ('0','1')+BLOCKS:
            w = tile+right
            h = ZERO
            cost = 0
            for i,c in enumerate(tile):
                cost += p[w[i:i+6],h]-p[ZERO,ZERO]
                _,h = column(int(c),h)
            require(h==ZERO)
            edges.append((right,w[:5],cost,int(tile!='0')))
            if w[:5] not in vertices:
                vertices.append(w[:5])
    for sign,limit in ((3,13),(-1,21)):
        H = {'00000':0}
        for _ in vertices:
            for a,b,y,k in edges:
                if a in H:
                    v = H[a]+sign*y-limit*k
                    H[b] = max(H.get(b,v),v)
        require(len(H)==len(vertices) and H['00000']==0)
        require(all(H[b]>=H[a]+sign*y-limit*k for a,b,y,k in edges))
    return len(queue),len(vertices),result


if __name__ == '__main__':
    print(certificate())
    print(mixed_certificate())
    for line in series():
        print(*line)
