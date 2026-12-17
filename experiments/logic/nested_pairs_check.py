"""Independent finite controls for R764 and R780–782."""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations, product
from random import Random

from . import nested_decode as decoder, nested_decode_check as direct, nested_pairs as pairs


def traces(depth):
    """All discrepancy columns from R757, packed into int bits T."""
    size = 2<<depth
    out = [0]
    for j in range(1,size):
        delta = bytearray(size-1)
        delta[j-1] = 1
        directions,bits = decoder.mixed(delta)
        out.append(sum(b<<i for i,b in enumerate(directions+bits)))
    return out


def cases(columns):
    yield (),0
    for i,j in combinations(range(len(columns)),2):
        yield (i,j) if i else (j,),columns[i]^columns[j]


def physical(depth,random_starts=None):
    """Flip the actual measured history, decode it and check all actual registers."""
    n = 1<<depth
    if random_starts is None:
        if depth>2:
            raise ValueError("Full physical enumeration limited to D <= 2")
        starts = product(range(2),repeat=3*n-2)
    else:
        rng = Random(764)
        starts = (rng.choices((0,1),k=3*n-2) for _ in range(random_starts))
    count = 0
    for start in starts:
        tree = direct.start(depth,start[:n-1],start[n-1:2*n-2],start[2*n-2:])
        dirs,bits = direct.original(tree)
        record = direct.observe(tree,2*n-1)
        for errors,_ in cases([0]*(2*n)):
            changed = record.copy()
            for j in errors:
                changed[j-1] ^= 1
            d,b = decoder.state(changed)
            mask = direct.xor(d+b,dirs+bits)
            if any(mask[t]!=pairs.response(n,t,errors) for t in range(1,2*n)):
                raise AssertionError((depth,errors,start))
            if pairs.resolve(mask[n:],depth,lambda ts:[mask[t] for t in ts])!=errors:
                raise AssertionError(("resolve",depth,errors))
            count += 1
    return count


def exhaustive(depth):
    """All distinct error sets including clean. Probe only the R757 discrepancies."""
    n = 1<<depth
    groups = defaultdict(list)
    repaired = set()
    repair = sum(1<<t for t in pairs.fixed(depth,"repair"))
    detect = sum(1<<t for t in pairs.fixed(depth,"detect"))
    worst = [0]*depth
    columns = traces(depth)
    for errors,value in cases(columns):
        groups[value>>n].append(errors)
        if bool(value&detect)!=bool(errors):
            raise AssertionError(("detect",depth,errors))
        if value&repair in repaired:
            raise AssertionError(("repair",depth,errors))
        repaired.add(value&repair)

        def probe(ts):
            return [(value>>t)&1 for t in ts]

        if pairs.classify(depth,probe)!=(errors if len(errors)<2 else None):
            raise AssertionError(("count",depth,errors))
    imitations = 0
    for group,options in groups.items():
        mask = [(group>>i)&1 for i in range(n)]
        if sorted(pairs.candidates(mask))!=sorted(options):
            raise AssertionError(("group",depth,mask,options))
        if any(len(option)==1 for option in options):
            imitations += sum(len(option)==2 for option in options)
        for option in options:
            value = 0
            for j in option:
                value ^= columns[j]
            # Only the all-ones class can need multiple rounds.
            rounds = range(1,depth+1) if group==(1<<n)-1 else (1,)
            for r in rounds:
                calls = []

                def visit(ts):
                    calls.append(ts)
                    return [(value>>t)&1 for t in ts]

                if pairs.resolve(mask,r,visit)!=option or len(calls)>r:
                    raise AssertionError((depth,option,r,calls))
                worst[r-1] = max(worst[r-1],sum(map(len,calls)))
    expected = [sum(pairs.direction_plan(depth,r)) for r in range(1,depth+1)]
    if (len(groups),imitations,worst)!=(n*(n-1)+2,3*(n-1),expected):
        raise AssertionError((depth,len(groups),imitations,worst))
    return len(repaired),len(groups),imitations,worst


def brute_fixed(depth):
    """Try every subset of physical bits, without using the theoretical bounds."""
    if not 1<=depth<=3:
        raise ValueError("Use D=1..3")
    n = 1<<depth
    values = list(cases(traces(depth)))
    best = [2*n]*3
    for subset in range(1<<(2*n-1)):
        mask = subset<<1
        seen = {}
        separates = corrects = True
        for errors,v in values:
            key = v&mask
            if key in seen:
                corrects = False
                if key==0:
                    break
                if seen[key]!=len(errors):
                    separates = False
            seen[key] = len(errors)
        else:
            for i,ok in enumerate((True,separates,corrects)):
                if ok:
                    best[i] = min(best[i],subset.bit_count())
    return tuple(best)


def brute_rounds(depth):
    """Independent minimax on all arrow subsets in the all-ones leaf class."""
    if not 1<=depth<=4:
        raise ValueError("Use D=1..4")
    n = 1<<depth
    rows = tuple(value for _,value in cases(traces(depth)) if value>>n==(1<<n)-1)

    @lru_cache(None)
    def cost(group,rounds):
        if len(group)<=1:
            return 0
        best = n
        for subset in range(1,1<<(n-1)):
            size = subset.bit_count()
            if size>=best:
                continue
            parts = defaultdict(list)
            for x in group:
                parts[x&(subset<<1)].append(x)
            if len(parts)==len(group):
                best = size
            elif rounds>1 and len(parts)>1:
                biggest = max(cost(tuple(g),rounds-1) for g in parts.values())
                best = min(best,size+biggest)
        return best

    return [cost(rows,r) for r in range(1,depth+1)]


if __name__=="__main__":
    for d in range(1,5):
        print("physical starts x errors",d,physical(d,None if d<3 else 5))
    for d in range(1,8):
        print("depth / cases / masks / imitations / worst",d,*exhaustive(d))
    for d in range(1,4):
        print("all fixed register sets",d,brute_fixed(d))
    for d in range(1,5):
        print("all first packets and minimax",d,brute_rounds(d))
