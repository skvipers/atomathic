"""R786, R788, R789, R801–803. Repair up to two reading errors in batches."""
import argparse
from functools import lru_cache

from . import nested_pairs as pairs, nested_threshold as threshold
from . import nested_pair_lower as exact, nested_pairs_check as controls
from . import nested_pair_grid as grid, nested_pair_shifts as shifts


def _rounds(depth,rounds):
    pairs.leaves(depth)
    if type(rounds) is not int or rounds<1:
        raise ValueError("Positive round limit required")
    return min(depth,rounds)


def lower(depth,rounds):
    """Information plus the nested family of early adjacent pairs."""
    r = _rounds(depth,rounds)
    n = 1<<depth
    if r==1:
        return 3*n//2
    if depth==6 and r==2:
        return 26
    weighted = shifts.lower(depth) if r==2 else 0
    return max(2*depth+1+int(5<=depth<=7),sum(threshold.plan(n,rounds)),weighted)


def _two(n):
    # First: samples on the outer grid and all directions at width block.
    # Second: two blocks, the first two blocks, or a coarse group label.
    options = []
    for h in range(1,n.bit_length()-1):
        block = 1<<h
        count = n//block
        first = 3*count//2+block-int(count==2)
        last = max(2*block-2,3*count//2-1)
        options.append((first+last,block))
    return min(options)


@lru_cache(maxsize=256)
def _two_plan(depth):
    plain,_ = _two(1<<depth)
    staggered = sum(grid.Plan(depth).budget())
    return min(plain,staggered),staggered<plain


def budget(depth,rounds):
    n = pairs.leaves(depth)
    r = _rounds(depth,rounds)
    if r==1 or depth<=3:
        return 3*n//2
    if r==2:
        return 26 if depth==6 else _two_plan(depth)[0]
    width = 1<<((depth+r-1)//r)
    return 7*width//2+4*depth+(3*width-2)*(r-1)


def _answer(a,b):
    return tuple(sorted(j for j in (a,b) if j))


@lru_cache(maxsize=1)
def _six_classes():
    groups = {}
    mask = sum(1<<t for t in exact.FIRST)
    for errors,value in controls.cases(controls.traces(6)):
        groups.setdefault(value&mask,{})[value] = errors
    return groups


@lru_cache(maxsize=2948)
def _six_second(key):
    return exact.second_packet(_six_classes()[key])


def _six(ask):
    """R789. First answer chooses the entire second packet before any more replies."""
    bits = ask(exact.FIRST)
    key = sum(bits[t]<<t for t in exact.FIRST)
    group = _six_classes().get(key)
    if not group:
        raise ValueError("Inconsistent first batch")
    extra = _six_second(key)
    bits = ask(extra)
    for value,errors in group.items():
        if all((value>>t)&1==bits[t] for t in extra):
            return errors
    raise ValueError("Inconsistent second batch")


def _grid(n,block):
    """Internal leaf and direction boundaries, plus the endpoint n."""
    yield from range(n+block-1,2*n,block)
    yield from range(n//2+block-1,n,block)


def _outer(n,block,bits):
    """If the coarse blocks are different, find their two left endpoints."""
    count = n//block
    leaves = [bits[n+s-1] for s in range(block,n+1,block)]
    last = [bits[n//2+s-1] for s in range(block,n//2+1,block)]
    if leaves[-1]:
        # Late block v gives a prefix or suffix. No marks means v=0.
        weight = sum(last)
        v = weight if last[0] or not weight else count-weight
        u = sum(b^(v<s) for s,b in enumerate(leaves,1))
        return u*block,n+v*block
    changes = [i for i,b in enumerate(leaves) if b]
    if changes:
        offset = n if any(last) else 0
        return offset+changes[0]*block,offset+(changes[-1]+1)*block
    return None


def _cuts(lo,stop,width):
    length = stop-lo
    return [lo+i*length//min(length,width) for i in range(1,min(length,width))]


def _shrink(lo,stop,cuts,at_least):
    for cut in cuts:
        if not at_least(cut):
            return lo,cut
        lo = cut
    return lo,stop


def _refine(n,ranges,width,ask):
    """Two known disjoint intervals. In mixed halves, refine the late one first."""
    spans = list(ranges)
    mixed = spans[0][0]<n<=spans[1][0]

    def register(i,cut):
        if mixed and i==1:
            return n//2+(cut-1)%(n//2)
        return n-1+cut%n

    while any(end-start>1 for start,end in spans):
        steps = [_cuts(a,b,width) for a,b in spans]
        bits = ask(register(i,cut) for i in (0,1) for cut in steps[i])
        for i in (1,0):
            a,b = spans[i]

            def after(cut):
                t = register(i,cut)
                return bits[t]^pairs.response(n,t,(a,spans[1-i][0]))

            spans[i] = _shrink(a,b,steps[i],after)
    return _answer(spans[0][0],spans[1][0])


def _two_rounds(n,ask):
    _,block = _two(n)
    bits = ask((*_grid(n,block),*range(block,2*block)))
    outer = _outer(n,block,bits)
    if outer:
        return _refine(n,[(a,a+block) for a in outer],block,ask)
    marks = [i for i in range(block) if bits[block+i]]
    if not marks:
        # Either clean, or both positions are in one of the first two blocks.
        bits = ask(range(n,n+2*block-1))
        return tuple(j for j in range(1,2*block)
                     if bits[n-1+j]^(bits[n+j] if j+1<2*block else 0))
    u,v = marks[0],marks[-1]+1
    queries,decode = grid.label_plan(n,block,u+1,range(2,2*n//block))
    q = decode(ask(queries))
    return _answer(q*block+u,q*block+v)


def _landmarks(block):
    return sorted({1,2,3}|{1<<j for j in range(block.bit_length()-1)})


def _same_shell(n,width,delta,bits,ask):
    """Recover a common block label and an independent inner offset in parallel."""
    if not delta:
        return ()
    half = 1<<(delta.bit_length()-1)
    block = 2*half
    count = 2*n//block
    period = max(1,width//half)
    rem = 0

    def aligned(p,t):
        return (p+t)*block+half-1

    first = not bits[aligned(1,0)]
    label = 1 if first else None
    small = None
    if not first and period>1:
        hit = next((i for i in range(period) if bits[aligned(period,i)]),None)
        if hit is None:
            small = range(2,2*period)
        else:
            rem = hit
    lo,stop = 0,half
    while label is None or stop-lo>1:
        cuts = _cuts(lo,stop,width)
        # In block 1 use actual leaves. Higher blocks activate width block.
        base = n+block-1 if first else block-1
        queries = [base+c for c in cuts]
        direct = None
        if label is None:
            if small is not None or count<=2*width*period:
                labels = small if small is not None else range(2*period+rem,count,period)
                extra,direct = grid.label_plan(n,block,half,labels)
                queries.extend(extra)
            else:
                extra = [aligned(period*width,rem+j*period) for j in range(width)]
                queries.extend(extra)
        bits = ask(queries)
        lo,stop = _shrink(lo,stop,cuts,lambda c:not bits[base+c])
        if label is not None:
            continue
        if direct:
            label = direct(bits)
        else:
            digit = next((j for j,t in enumerate(extra) if bits[t]),None)
            if digit is None:
                small = range(2*period+rem,2*period*width,period)
            else:
                rem += digit*period
                period *= width
    return _answer(label*block+lo,label*block+(lo^delta))


def locate(depth,rounds,probe):
    """Call probe(batch) once per round for previously unseen physical bits."""
    n = pairs.leaves(depth)
    r = _rounds(depth,rounds)
    bits = {}

    def ask(registers):
        batch = tuple(sorted({t for t in registers if t not in bits}))
        if batch:
            bits.update(zip(batch,pairs._answers(probe,batch),strict=True))
        return bits

    if r==1 or depth<=3:
        ask(pairs.fixed(depth,"repair"))
        mask = [bits[n+i] for i in range(n)]
        return pairs.resolve(mask,1,lambda ts:[bits[t] for t in ts])
    if r==2:
        if depth==6:
            return _six(ask)
        if _two_plan(depth)[1]:
            return grid.solve(grid.Plan(depth),ask)
        return _two_rounds(n,ask)

    width = 1<<((depth+r-1)//r)
    block = n//width
    marks = _landmarks(block)
    initial = set(_grid(n,block))
    initial.update(n-1+s for s in marks)
    initial.update(n//2-1+s for s in marks)
    initial.update([2]+[(2<<h)-1 for h in range(1,depth)])
    for h in range(block.bit_length()-1):
        half = 1<<h
        length = 2*half
        p = max(1,width//half)
        initial.add(length+half-1)
        initial.update((p+t)*length+half-1 for t in range(p))
    ask(initial)
    outer = _outer(n,block,bits)
    if outer:
        return _refine(n,[(a,a+block) for a in outer],width,ask)
    on = [i for i,s in enumerate(marks) if bits[n-1+s]]
    if on:
        # Distinct shells inside one outer block can only be in block 0 or n.
        offset = n if bits[n//2-1+marks[on[0]]] else 0
        edges = [offset]+[offset+s for s in marks]+[offset+block]
        i,j = on[0],on[-1]+1
        return _refine(n,[(edges[i],edges[i+1]),(edges[j],edges[j+1])],width,ask)
    delta = bits[2]^bits[3]
    delta += sum(bits[(2<<h)-1]<<h for h in range(1,depth))
    return _same_shell(n,width,delta,bits,ask)


def run(depth,rounds,errors):
    n = pairs.leaves(depth)
    if len(errors)>2 or len(set(errors))!=len(errors) or any(not 1<=j<2*n for j in errors):
        raise ValueError("Use up to two distinct reading indices")
    sizes = []

    def probe(ts):
        sizes.append(len(ts))
        return [pairs.response(n,t,errors) for t in ts]

    result = locate(depth,rounds,probe)
    if result!=tuple(sorted(errors)) or len(sizes)>rounds or sum(sizes)>budget(depth,rounds):
        raise AssertionError((depth,rounds,errors,result,sizes))
    return sizes


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=6)
    parser.add_argument("--rounds",type=int,default=2)
    parser.add_argument("--errors",nargs="*",type=int,default=[13,77])
    args = parser.parse_args()
    d,r = args.depth,args.rounds
    print("depth / rounds / bounds",d,r,lower(d,r),budget(d,r))
    print("found",args.errors,"batches",run(d,r,args.errors))
