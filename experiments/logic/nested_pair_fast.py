"""R785. Adaptive two-error repair at large depth with no table of positions."""
import argparse
from functools import lru_cache

from . import nested_batches as batches
from .nested_pairs import leaves, response


def _ceil_log(n):
    return (n-1).bit_length()


@lru_cache(None)
def split(span):
    """Cost above the reserved ascending probes, and remaining upper span."""
    bits = _ceil_log(span)
    best = (2*bits,0)
    if span>=3:
        for keep in range(1,min(span//2,2*bits+1)+1):
            fail = 2*_ceil_log(span-keep)+1-keep
            best = min(best,(2+max(split(keep)[0],fail),keep))
    return best


def budget(depth):
    leaves(depth)
    if depth==1:
        return 3
    return 2*depth+max(split(k+1)[0] for k in range(2,depth+1))


def _binary(lo,hi,at_least):
    while lo<hi:
        mid = (lo+hi+1)//2
        if at_least(mid):
            lo = mid
        else:
            hi = mid-1
    return lo


def _word(j):
    """The selected direction checks on 0..n-1, in ordinary binary."""
    return j^(1<<(j.bit_length()-1)) if j>=4 else 0


def _options(k,h,y,rho,sigma):
    """Ordered coarse positions after finding the two leading exponents."""
    for a,b in sorted({(rho,sigma),(sigma,rho)}):
        if a<int(h==0) or (a==k-1)!=(b==k-1):
            continue
        lost = 1<<(a-1) if 0<a<=b else 0
        if lost and y>=lost:
            continue
        for extra in ((0,lost) if lost else (0,)):
            if (b if extra and b>a else a)!=rho:
                continue
            z = y+extra
            if z>=1<<max(0,min(a,b)):
                continue
            first = 2*((1<<a)+z)+1
            base = 2*((1<<b)+z) if b>=0 else 0
            yield first,base
            if b<0 or (b==0 and h==0):
                yield first,base+1


def _coarse(n,k,h,read):
    """Recover the two different length-2**h cells. First is the flagged one."""
    if k==1:
        return 3,2
    unit = 1<<h
    block = 2*unit
    y = 0
    bits = 0

    def aligned(order,t):
        return read(((1<<order)+t)*block+unit-1)

    def advance(stop):
        nonlocal bits,y
        while bits<stop:
            t = y+(1<<bits)
            bits += 1
            if aligned(bits,t):
                y = t

    def large_first(bound):
        if bound==0:
            return 1
        return aligned(bound-1,y%(1<<(bound-1)))

    def separated(bound):
        return read(n-1+(block<<bound))

    lo = -1
    while True:
        span = k-lo
        keep = split(span)[1]
        if not keep:
            advance(k-2)
            rho = _binary(max(0,lo),k-1,large_first)
            sigma = _binary(lo,k-1,lambda b:separated(b)^(rho>=b))
            break
        cut = k-keep
        advance(cut-1)
        high = large_first(cut)
        other = high^separated(cut)
        if high and other:
            lo = cut
            continue
        rho = _binary(cut if high else max(lo,0),k-1 if high else cut-1,large_first)
        sigma = _binary(cut if other else lo,k-1 if other else cut-1,
                        lambda b:separated(b)^(rho>=b))
        break
    choices = list(_options(k,h,y,rho,sigma))
    if len(choices)==1:
        return choices[0]
    if len(choices)!=2:
        raise AssertionError(("Invalid coarse class",k,h,y,rho,sigma,choices))
    # A leaf between two possible coarse positions separates the final pair.
    for slot in sorted(set(choices[0]+choices[1])):
        cut = slot*unit%n
        if not cut:
            continue
        t = n-1+cut
        answers = tuple(response(n,t,(i*unit for i in option)) for option in choices)
        if answers[0]!=answers[1]:
            return choices[read(t)^answers[0]]
    raise AssertionError("Indistinguishable coarse alternatives")


def locate(depth,probe):
    """Ask probe(T) for physical mismatches and return the sorted error tuple."""
    n = leaves(depth)
    cache = {}

    def read(t):
        if t not in cache:
            b = probe(t)
            if b not in (0,1):
                raise ValueError("Binary register discrepancy required")
            cache[t] = int(b)
        return cache[t]

    def leaf(s):
        return read(n+s-1)

    def answer(a,b):
        return tuple(sorted(j for j in (a,b) if j))

    if depth==1:
        for errors in ((),(1,),(2,),(3,),(1,2),(1,3),(2,3)):
            if all(response(n,t,errors)==read(t) for t in (1,2,3)):
                return errors
        raise ValueError("Inconsistent answers")

    if leaf(n):
        # Positions in different halves. Last direction layer sees only the late one.
        m = n//2
        v = batches.locate(depth-1,depth-1,lambda offsets:[read(m+i) for i in offsets]) or 0
        j = _binary(0,n-1,lambda s:leaf(s)^(v<s))
        return answer(j,n+v)

    for h in range(depth-1,-1,-1):
        # At h=0 the preceding Gray bit is known to have XOR zero.
        if read((2<<h)-1 if h else 2):
            x,y = _coarse(n,depth-h,h,read)
            size = 1<<h

            def refine(slot,other):
                start = slot*size
                second = other*size%n
                return start+_binary(0,size-1,lambda i:leaf(start%n+i)^(second>=start%n+i))

            return answer(refine(x,y),refine(y,x))

    # Identical codes. Only early positions can collide.
    for h in range(depth-1,1,-1):
        base = 1<<h
        if leaf(base):
            small = _binary(0,base-1,lambda s:1^leaf(s))
            return answer(small,base+_word(small))
    return tuple(i for i in range(1,4) if leaf(i)^(leaf(i+1) if i<3 else 0))


def run(depth,errors):
    n = leaves(depth)
    if len(errors)>2 or len(set(errors))!=len(errors) or any(not 1<=j<2*n for j in errors):
        raise ValueError("Use up to two distinct reading indices")
    asked = []

    def probe(t):
        asked.append(t)
        return response(n,t,errors)

    result = locate(depth,probe)
    if result!=tuple(sorted(errors)) or len(asked)>budget(depth):
        raise AssertionError((depth,errors,result,asked))
    return result,asked


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=40)
    parser.add_argument("--errors",nargs="*",type=int)
    args = parser.parse_args()
    size = leaves(args.depth)
    given = args.errors if args.errors is not None else (size//2,size+size//2)
    result,questions = run(args.depth,given)
    print("depth / recovered / used / upper bound",args.depth,result,len(questions),budget(args.depth))
