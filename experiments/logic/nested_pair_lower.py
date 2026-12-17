"""R789. Lower bounds for two exact batches and two possible history errors.

The small Python controls use the R757 inverse directly. The full negative
search is in native/nested_pair_lower.cpp. Its --audit mode supplies only a
first batch, a response, and the proposed second budget for every final test.
"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
from math import isqrt
from pathlib import Path
import subprocess

from .nested_pairs import leaves
from .nested_pairs_check import cases, traces


FIRST = (4,5,6,7,8,13,14,19,31,42,55,64,72,115)


def second_packet(rows):
    """Construct a fixed separating packet. Each input integer uses bits T=1..127."""
    order = (*range(64,128),*range(1,64))
    pending = [x^y for x,y in combinations(rows,2)]
    if any(not mask or mask&1 or mask>>128 for mask in pending):
        raise ValueError("Expected distinct R757 rows of a depth-six tree")
    packet = []
    while pending:
        t = max(order,key=lambda t:sum(mask>>t&1 for mask in pending))
        packet.append(t)
        pending = [mask for mask in pending if not (mask>>t&1)]
    return tuple(packet)


def witness():
    """Verify all 8129 histories with the 14+12 construction."""
    first = sum(1<<t for t in FIRST)
    groups = defaultdict(list)
    for _,row in cases(traces(6)):
        groups[row&first].append(row)
    sizes = Counter()
    for rows in groups.values():
        extra = second_packet(rows)
        mask = sum(1<<t for t in extra)
        if mask&first or len({row&mask for row in rows})!=len(rows):
            raise AssertionError("Ambiguous second packet")
        sizes[len(extra)] += 1
    return len(groups),max(map(len,groups.values())),dict(sorted(sizes.items()))


def first_floor(depth,b):
    """Necessary first-batch size for b >= 1 from weighted adjacent pairs."""
    n = leaves(depth)
    if depth<2 or type(b) is not int or b<1:
        raise ValueError("Use D >= 2 and a positive second budget")
    m = n//2
    q = m//(b+1)
    return (3*m+(2*b-1)*q)//(b+1)


def weighted_lower(depth):
    """Minimize the weighted inequality exactly, with the information bound.

    This is a relaxation of the search problem. See NESTED_PAIR_LOWER.md
    for the quadratic and the exception at small depth.
    """
    n = leaves(depth)
    if depth==1:
        return 3
    if depth<6:
        return max(2*depth+1,min(b+first_floor(depth,b) for b in range(1,3*n//2)))
    s = isqrt(10*n)
    residue = (3*s+11)%30
    distance = min(residue,30-residue)
    return s-3-int(6*s>=179+9*(10*n-s*s)+distance*distance)


def geometry(depth):
    """Test laminar supports, late copies and both moving cut families via R757."""
    n = leaves(depth)
    if depth<2:
        raise ValueError("Use D >= 2")
    m = n//2
    col = traces(depth)
    delta = [x^y for x,y in zip(col[:n],col[1:n+1])]
    supports = [sum(1<<j for j,v in enumerate(delta) if v>>t&1) for t in range(1,2*n)]
    if any(supports[m-1:n-1]):
        raise AssertionError("A final direction saw an early adjacent pair")
    for x,y in combinations(supports,2):
        if (x&y) not in (0,x,y):
            raise AssertionError(("crossing supports",x,y))
    for j in range(m,n):
        late = col[n+j]^col[(n+j+1)%(2*n)]
        if delta[j]^late!=1<<j:
            raise AssertionError(("late copy",j+1))
    # Fixed projections have only one change as the offset advances.
    for h in range(1,depth):
        width = 1<<h
        x = 2*width
        rows = [col[x+i]^col[(x+width+i)%(2*n)] for i in range(width+1)]
        for i,(p,q) in enumerate(zip(rows,rows[1:])):
            start = n+x%n+i
            if p^q!=(1<<start | 1<<(start+width)):
                raise AssertionError(("moving leaf cuts",width,i))
    return len(col)


def profiles(cost):
    """D=6 profiles (second budget, upper directions, leaves, final directions)."""
    for b in range(1,cost):
        k = cost-b
        q = 32//(b+1)
        for f in range(q,k-q+1):
            for l in range(q,k-f+1):
                a = k-f-l
                if (a+1)*(b+1)+f+2*l>=97:
                    yield b,a,l,f


def small_screen():
    """Independent Python rejection at price 22, before packing extra conflicts."""
    columns = traces(6)
    d = [x^y for x,y in zip(columns[:64],columns[1:65])]
    sets = [sum(1<<j for j,v in enumerate(d) if v>>t&1) for t in range(1,32)]

    def weight(s):
        return s.bit_count()+(s>>32).bit_count()

    def partitions(end,h,left,capacity,b):
        if weight(left)>h*(b+1)+b+capacity:
            return
        if not h:
            yield (left,)
            return
        for i in range(h-1,end):
            group = sets[i]&left
            cost = max(0,weight(group)-b-1)
            if cost<=capacity:
                for p in partitions(i,h-1,left^group,capacity-cost,b):
                    yield (*p,group)

    def cut_sets(size,k,b):
        for choices in combinations(range(size),k):
            marks = [0,*sorted((s%32)+1 for s in choices),33]
            if all(y-x<=b+1 for x,y in zip(marks,marks[1:])):
                yield sum(1<<j for j in choices)

    result = {}
    for b,a,l,f in profiles(22):
        total = trials = kept = 0
        leaf_sets = list(cut_sets(64,l,b))
        final_sets = list(cut_sets(32,f,b))
        for part in partitions(31,a,(1<<64)-1,f+2*l,b):
            total += 1
            for L in leaf_sets:
                for F in final_sets:
                    trials += 1
                    groups = [g&~L for g in part]
                    if all(weight(g)-((g>>32)&F).bit_count()<=b+int(j>0)
                           for j,g in enumerate(groups)):
                        kept += 1
        result[b] = total,trials,kept
    return result


def _unpack(value):
    """Native words leave bit 63 unused. The Python decoder leaves bit 0 unused."""
    return ((value&((1<<63)-1))<<1)|(value>>64<<64)


def _branch(columns,packet,answer):
    index = defaultdict(list)
    if not answer:
        yield 0
    for v in columns:
        code = v&packet
        for w in index.get(code^answer,()):
            yield v^w
        index[code].append(v)


@lru_cache(maxsize=8192)
def _possible(clauses,b):
    if not clauses:
        return True
    if not b:
        return False
    occupied = 0
    credits = b
    for mask in clauses:
        if not occupied&mask:
            credits -= 1
            if credits<0:
                return False
            occupied |= mask
    # Unlike the fast solver, branch on every bit of the first remaining clause.
    choice = clauses[0]
    while choice:
        bit = choice&-choice
        residual = tuple(m for m in clauses if not m&bit)
        if _possible(residual,b-1):
            return True
        choice ^= bit
    return False


def splittable(rows,b):
    """Can b non-adaptive binary checks distinguish this class?"""
    if b<0 or len(set(rows))!=len(rows):
        return False
    if len(rows)<=b+1:
        return True
    if len(rows)>1<<b:
        return False
    masks = sorted({x^y for x,y in combinations(rows,2)},key=int.bit_count)
    clauses = []
    for m in masks:
        if not any((c&m)==c for c in clauses):
            clauses.append(m)
    return _possible(tuple(clauses),b)


def audit(executable,first_b=1,last_b=24):
    """Independently replay every final rejection at price 25."""
    if not 1<=first_b<=last_b<=24:
        raise ValueError("Use 1 <= first_b <= last_b <= 24")
    result = subprocess.run([str(Path(executable).resolve()),"--audit","25",
                             str(first_b),str(last_b)],check=True,text=True,capture_output=True)
    columns = traces(6)
    count = Counter()
    seen = set()
    processed = []
    try:
        for line in result.stdout.splitlines():
            fields = line.split()
            if fields[0]=="reject":
                _,b,packet,answer = fields
                b = int(b)
                packet = _unpack(int(packet,16))
                answer = _unpack(int(answer,16))
                if (packet.bit_count()+b!=25 or not first_b<=b<=last_b or
                        answer&~packet or packet in seen):
                    raise AssertionError(("bad rejection",line))
                rows = list(_branch(columns,packet,answer))
                if splittable(rows,b):
                    raise AssertionError(("second batch possible",line))
                seen.add(packet)
                count[b] += 1
            if fields[0]=="b":
                b = int(fields[1])
                processed.append(b)
                if count[b]!=int(fields[fields.index("packed")+1]):
                    raise AssertionError(("missing branches",line))
        if processed!=list(range(first_b,last_b+1)):
            raise AssertionError(("incomplete run",processed))
        return dict(sorted(count.items()))
    finally:
        _possible.cache_clear()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=6)
    parser.add_argument("--geometry",action="store_true")
    parser.add_argument("--witness",action="store_true",help="D=6, verify the 14+12 packet")
    parser.add_argument("--screen",action="store_true",help="D=6, price 22")
    parser.add_argument("--audit",type=Path,help="D=6, run the compiled negative search for 25")
    args = parser.parse_args()
    print("weighted lower",weighted_lower(args.depth))
    if args.geometry:
        print("R757 columns",geometry(args.depth))
    if args.witness:
        print("D=6, positive witness",witness())
    if args.screen:
        print("D=6, price 22",small_screen())
    if args.audit:
        print("D=6, price 25",audit(args.audit))
