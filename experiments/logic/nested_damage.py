"""R759–763. One inverted root reading, its spatial support and correction."""
import argparse
from itertools import product

from . import nested_decode as decoder, nested_decode_check as check
from . import nested_observer as obs


def leaves(depth):
    if type(depth) is not int or depth<1:
        raise ValueError("Positive integer depth required")
    return 1 << depth


def intervals(depth,j):
    """Yield (layer width, before, after), as ranges of one-based R749 numbers.

    Physical leaves are the final layer. Depth counts only the arrow layers.
    """
    n = leaves(depth)
    if type(j) is not int or not 1<=j<2*n:
        raise ValueError("Reading outside the reconstructed prefix")
    for level in range(depth+1):
        m = 1 << level
        before = range(max(m,j),min(2*m,j+m))
        if m==1 or m==n:
            after = before
        elif j<=2*m:
            after = range(0)
        else:
            q = j%(2*m)
            after = range(max(m,q),min(2*m,q+m))
        yield m,before,after


def counts(depth,j):
    """Total effective errors, physical arrow errors, leaf errors."""
    n = leaves(depth)
    before = directions = 0
    for m,a,b in intervals(depth,j):
        before += max(0,a.stop-a.start)
        if m!=n:
            directions += max(0,b.stop-b.start)
    return before,directions,min(j,2*n-j)


def peak(depth):
    """The maximum physical weight is also one index attaining that weight."""
    return 2*((2*leaves(depth))//3)


def locate(depth,mismatch):
    """Query trusted leaf discrepancies by zero-based visit order.

    Assumes at most one substitution in the minimal prefix. Return its
    one-based position, or None for a clean record.
    """
    n = leaves(depth)
    prefix = bool(mismatch(0))
    lo,hi = 1,n
    while lo<hi:
        mid = (lo+hi)//2
        if bool(mismatch(mid))==prefix:
            lo = mid+1
        else:
            hi = mid
    if prefix:
        return lo
    return None if lo==n else n+lo


def repair(record,period,parity=1):
    """Correct at most one substitution in 2P-1 readings.

    Return the error position (one-based or None) and the corrected first period.
    parity=1 for an absolute root history; parity=0 for differences.
    """
    if type(period) is not int or period<2 or period&(period-1) or parity not in (0,1):
        raise ValueError("Expected power-of-two period and binary parity")
    data = bytearray(record)
    if len(data)!=2*period-1 or any(b>1 for b in data):
        raise ValueError("Expected 2P-1 binary readings")
    word = data[:period]
    bad_first = sum(word)%2 != parity
    error = None
    for i,b in enumerate(data[period:]):
        if word[i]!=b:
            if error is not None:
                raise ValueError("More than one corrupted phase")
            error = i+1 if bad_first else period+i+1
    if bad_first:
        if error is None:
            error = period
        word[error-1] ^= 1
    return error,word


def supports(depth,j):
    """Zero-based bit strings in time-of-first-appearance order, root first."""
    size = 2*leaves(depth)-1
    before,after = bytearray(size),bytearray(size)
    for _,a,b in intervals(depth,j):
        for x in a:
            before[x-1] = 1
        for x in b:
            after[x-1] = 1
    return before,after


def physical_check(depth):
    """Map all noiseless traces to registers by running the original dynamics.

    No R757 inverse is used to build this table. One-based j flips bit j-1.
    """
    n = leaves(depth)
    if depth>3:
        raise ValueError("Exhaustive state table is limited to depth three")
    states = {}
    for fields in product(range(2),repeat=2*n-1):
        tree = check.start(depth,[0]*(n-1),fields[:n-1],fields[n-1:])
        dirs,bits = check.original(tree)
        record = check.observe(tree,2*n-1)
        key = sum(b<<i for i,b in enumerate(record))
        states[key] = int.from_bytes(dirs[1:]+bits,"little")
    if len(states)!=1<<(2*n-1):
        raise AssertionError("Trace collision")
    for j in range(1,2*n):
        expected = int.from_bytes(supports(depth,j)[1],"little")
        for key,value in states.items():
            if value ^ states[key^(1<<(j-1))] != expected:
                raise AssertionError((depth,j,key))
    return len(states)*(2*n-1)


def inverse_check(depth):
    """For every j check the complete R722 inverse, R757, and a direct replay."""
    n = leaves(depth)
    tree = check.start(depth,[0]*(n-1),[i%2 for i in range(n-1)],[int(i%3==0) for i in range(n)])
    directions,bits = check.original(tree)
    trace = check.observe(tree,2*n)
    for j in range(1,2*n):
        changed = trace.copy()
        changed[j-1] ^= 1
        # The decoder only sees the prefix. Complete it to the unique odd word.
        changed[-1] ^= 1
        recovered = obs.from_word(changed)
        d,b = check.original(recovered)
        effective,physical = supports(depth,j)
        if check.xor(d[1:]+b,directions[1:]+bits)!=physical:
            raise AssertionError(("R722",depth,j))
        if check.observe(recovered,2*n)!=changed:
            raise AssertionError(("replay",depth,j))
        if decoder.state(changed[:-1])!=(d,b):
            raise AssertionError(("R757",depth,j))
        if decoder.arrows(check.xor(trace[:-1],changed[:-1]))[1:]!=effective:
            raise AssertionError(("R756",depth,j))
    return 2*n-1


def repair_check(depth):
    p = 2*leaves(depth)
    if depth>3:
        raise ValueError("Exhaustive repair table is limited to depth three")
    total = 0
    for bits in product(range(2),repeat=p-1):
        word = bytearray((*bits,1-sum(bits)%2))
        record = word+word[:-1]
        for j in range(1,2*p):
            record[j-1] ^= 1
            if repair(record,p)!=(j,word):
                raise AssertionError((depth,bits,j))
            record[j-1] ^= 1
            total += 1
    return total


def show(r):
    return f"{r.start}..{r.stop-1}" if r.start<r.stop else "-"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--depth",type=int,default=6)
    p.add_argument("--error",type=int,default=86)
    p.add_argument("--exhaustive",action="store_true")
    args = p.parse_args()
    d,j = args.depth,args.error
    print("width / effective / physical")
    for m,a,b in intervals(d,j):
        print(m,show(a),show(b))
    print("effective / arrows / leaves",counts(d,j),"physical peak",peak(d))
    print("trusted leaf queries",d+1,"or continuous readings",4*leaves(d)-1)
    if args.exhaustive:
        for i in (1,2,3):
            print("depth",i,"state/inversion pairs",physical_check(i),"repairs",repair_check(i))
        print("R722, R757, replay",sum(inverse_check(i) for i in range(1,8)))
