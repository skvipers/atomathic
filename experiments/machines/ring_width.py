"""R589–591, R599, R601. Rotation, reflection and single-read width."""
import argparse
from collections import Counter
from functools import lru_cache
from itertools import combinations

from experiments.machines import five_bits as bits
from experiments.signals.read_bound import require
from experiments.machines import six_bits

# Bits indexed by the displayed assignment, A on the left.
FULL = '8566793c3ad64ea0'
LEFT,RIGHT = '001011','001101'
MODES = ('00','10','01','11')
NAMES = 'ABCDEFGH'


def rotate(w):
    return w[1:]+w[0]


@lru_cache(maxsize=2048)
def orbit(w,mirror=False):
    found = set()
    for _ in w:
        found.add(w)
        if mirror:
            found.add(w[::-1])
        w = rotate(w)
    return tuple(sorted(found))


@lru_cache(maxsize=16)
def classes(n,mirror=False):
    words = (f'{i:0{n}b}' for i in range(1<<n))
    return tuple(sorted({orbit(w,mirror) for w in words}))


def orbit_mask(w,mirror=False):
    return sum(1<<int(u,2) for u in orbit(w,mirror))


def ring6(mode):
    if mode not in MODES:
        raise ValueError('Укажите два значения для зеркальных узоров.')
    value = int(FULL,16)
    for w,c in zip((LEFT,RIGHT),mode):
        m = orbit_mask(w)
        value = value|m if c=='1' else value&~m
    return f'{value:016x}'


def polynomial(n,terms,mirror=True):
    """XOR of all distinct rotated/reflected monomials of each shape."""
    factors = [int(x,2) for t in terms for x in orbit(f'{t:0{n}b}',mirror)]
    return ''.join(str(sum(i&k==k for k in factors)%2) for i in range(1<<n))


@lru_cache(maxsize=16)
def example(n,mode='10'):
    if n==5:
        return bits.from_hex(bits.RING)
    if n==6:
        return six_bits.from_hex(ring6(mode))
    if n==7:
        return polynomial(7,(1,3,7,11))
    if n==8:
        return polynomial(8,(5,7,9,27,37,45,85,119))
    raise ValueError('Нужно от пяти до восьми клеток.')


def widths(n,t,remain):
    names = NAMES[:n]
    for part in combinations(names,remain):
        last = ''.join(part)
        order = ''.join(x for x in names if x not in part)+last
        yield last,bits.profile(names,t,order)[-1-remain]


def possible(n,mirror=False):
    masks = [orbit_mask(c[0],mirror) for c in classes(n,mirror)]
    # One representative per pair f, not f. Complements have the same width.
    for i in range(1<<(len(masks)-1)):
        yield sum(m for j,m in enumerate(masks[1:]) if (i>>j)&1)


def critical():
    """Only cuts after 4 may exceed eight for six inputs."""
    counts = {}
    ties = Counter()
    cols = (orbit_mask(LEFT),orbit_mask(RIGHT))
    for mirror in (False,True):
        axes = [int(c[0],2) for c in classes(6,mirror) if c[0].count('1')==2]
        cuts = [[(x,sum(1<<(x|z) for z in range(64) if not z&~p))
                 for x in range(64) if not x&p] for p in axes]
        bound = 0
        count = 0
        for v in possible(6,mirror):
            rank = min(len({(v&w)>>k for k,w in group}) for group in cuts)
            if rank>bound:
                count,bound = 0,rank
            if rank==bound:
                count+=2
            if rank==12:
                corrected = [v^c for c in cols]
                ties[tuple(sorted(bits.optimum('ABCDEF',f'{x:064b}'[::-1])[0]
                                  for x in corrected))]+=2
                # A cyclic XOR of identical local terms vanishes on a
                # doubled three-bit word. Every 12-state rule varies here.
                require(len({v>>(9*i)&1 for i in range(8)})==2)
        require(bound>8)
        counts[mirror] = (bound,count)
    require(counts=={False:(12,88),True:(10,92)})
    require(ties=={(8,9):40,(8,8):32,(9,9):8,(7,10):8})
    return counts,ties


def certificate():
    require([len(classes(n)) for n in range(5,9)]==[8,14,20,36])
    require([len(classes(n,True)) for n in range(5,9)]==[8,13,18,30])
    twins = {c[0] for c in classes(6) if c[0][::-1] not in c}
    require(twins=={LEFT,RIGHT})
    require(example(5)==polynomial(5,(1,3,15)))
    for n,m,expected in [(5,'10',8),(6,'00',7),(6,'10',12),(6,'01',12),
                         (6,'11',10),(7,'10',16),(8,'10',32)]:
        t = example(n,m)
        require(bits.optimum(NAMES[:n],t)[0]==expected)
        for group in classes(n,n!=6 or m[0]==m[1]):
            require(len({t[int(w,2)] for w in group})==1)
        if n>=7:
            require({d for p,d in widths(n,t,3)}=={expected})
        if n==6:
            p = six_bits.program(t)
            require(len(p)==6+(expected>7))
            bits.check_program('ABCDEF',t,p)
    return True


def verify_programs():
    """Check all rotation-invariant six-bit functions up to negation."""
    histogram = Counter()
    extra = Counter()
    for i,v in enumerate(possible(6)):
        if i%1024==0:
            print('Checked up to complement',i,flush=True)
        t = f'{v:064b}'[::-1]
        q = bits.optimum('ABCDEF',t)[0]
        p = six_bits.program(t)
        bits.check_program('ABCDEF',t,p)
        histogram[q]+=2
        extra[len(p)]+=2
        if len(p)>7:
            print('Fallback',hex(v),q,len(p),flush=True)
    require(sum(histogram.values())==16384)
    print('Widths',sorted(histogram.items()),'queries',sorted(extra.items()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all',action='store_true')
    args = parser.parse_args()
    certificate()
    print(critical())
    if args.all:
        verify_programs()
