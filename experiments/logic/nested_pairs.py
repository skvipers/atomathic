"""R764, R780–782. Zero, one or two corrupted readings of a binary nested tape.

Global register numbers T=1..n-1 name physical directions. T=n+s-1 names
the one-based leaf s in visit order. Probes return *discrepancies* with the
trusted initial bits. Reading 0 is a dummy with an identically zero column.
"""
import argparse

from . import nested_batches as batches
from .nested_damage import leaves


def column(n,t,j):
    """One entry of the R757 inverse by R760, including the zero column."""
    if not 1<=t<2*n or not 0<=j<2*n:
        raise ValueError("Invalid register or reading")
    if t>=n:
        return int(t-n<j<=t)
    if t==1:
        return int(j==1)
    width = 1<<(t.bit_length()-1)
    return int(j>2*width and t-width<j%(2*width)<=t)


def response(n,t,errors):
    bit = 0
    for j in errors:
        bit ^= column(n,t,j)
    return bit


def candidates(mask):
    """All compatible error tuples from a complete discrepancy mask of leaves."""
    n = len(mask)
    if n<2 or n&(n-1) or any(b not in (0,1) for b in mask):
        raise ValueError("Need a binary mask of length 2**D with D >= 1")
    cuts = [i for i in range(1,n) if mask[i]!=mask[i-1]]
    if not cuts:
        return [(n,)]+[(k,n+k) for k in range(1,n)] if mask[0] else [()]
    if len(cuts)==1:
        k, = cuts
        return [(k,),(n,n+k)] if mask[0] else [(n+k,),(k,n)]
    if len(cuts)==2:
        a,b = cuts
        return [(a,n+b),(b,n+a)] if mask[0] else [(a,b),(n+a,n+b)]
    raise ValueError("More than two transitions in the discrepancy mask")


def direction_plan(depth,rounds):
    """Additional worst-case checks after all leaves, allowing any direction."""
    leaves(depth)
    if type(rounds) is not int or rounds<1:
        raise ValueError("Positive round limit required")
    return (1,) if depth==1 else batches.plan(depth-1,rounds)


def _answers(probe,registers):
    answers = tuple(probe(registers))
    if len(answers)!=len(registers) or any(b not in (0,1) for b in answers):
        raise ValueError("Expected one discrepancy bit per register")
    return answers


def resolve(mask,rounds,probe):
    """Identify both errors with extra batches of trusted direction checks."""
    n = len(mask)
    m = n//2
    options = candidates(mask)
    depth = n.bit_length()-1
    direction_plan(depth,rounds)
    if len(options)==1:
        return ()
    if len(options)==2:
        # The difference changes only at an endpoint modulo m.
        positions = {m} | {m+j%m for pair in options for j in pair}
        for t in sorted(positions):
            if response(n,t,options[0])!=response(n,t,options[1]):
                bit, = _answers(probe,(t,))
                return options[bit^response(n,t,options[0])]
        raise AssertionError("Missing separating direction")

    def virtual(offsets):
        return _answers(probe,tuple(m+i for i in offsets))

    k = batches.locate(depth-1,rounds,virtual)
    return options[k or 0]


def fixed(depth,task):
    """An optimal fixed set. Return a lazy range for exponentially large sets."""
    n = leaves(depth)
    if task=="repair":
        return range(n//2,2*n)
    if task not in ("detect","count"):
        raise ValueError("Expected detect, count or repair")
    if depth==1 or (depth==2 and task=="detect"):
        return range(n if task=="detect" else 1,2*n)
    checks = [n,n+1,n+2]+[n-1+(1<<h) for h in range(2,depth+1)]
    checks += [2]+[(1<<h)-1 for h in range(2,depth+int(task=="count"))]
    return tuple(checks)


def classify(depth,probe):
    """Return () for clean, (j,) for one identified error, None for two."""
    n = leaves(depth)
    checks = fixed(depth,"count")
    bits = dict(zip(checks,_answers(probe,checks),strict=True))
    if not any(bits.values()):
        return ()
    if depth==1:
        possible = range(1,4)
    else:
        # The two low bits are Gray coded, the remaining ones are binary.
        low = (bits[2]^bits[3]) + 2*bits[3]
        low += sum(bits[(2<<h)-1]<<h for h in range(2,depth))
        if bits[n]:
            base = max(t-n+1 for t in checks if t>=n and bits[t])
            j = base if base<4 or base==n else base+low
        else:
            j = n+low
        possible = (j,)
    for j in possible:
        if j<2*n and all(column(n,t,j)==b for t,b in bits.items()):
            return (j,)
    return None


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=6)
    parser.add_argument("--rounds",type=int,default=2)
    parser.add_argument("--errors",nargs="*",type=int,default=[13,77])
    args = parser.parse_args()
    d = args.depth
    n = leaves(d)
    if d>18:
        parser.error("Use depth 1..18 to materialize the complete leaf mask")
    errors = tuple(sorted(args.errors))
    if len(errors)>2 or len(set(errors))!=len(errors) or not all(1<=j<2*n for j in errors):
        parser.error("Choose up to two distinct readings in the prefix")

    def observe(registers):
        return tuple(response(n,t,errors) for t in registers)

    def visit(registers):
        replies = observe(registers)
        print("directions",registers,"answers",replies)
        return replies

    for task in ("detect","count","repair"):
        print(task,len(fixed(d,task)))
    print("detected",any(observe(fixed(d,"detect"))),"classification",classify(d,observe))
    mask = observe(range(n,2*n))
    print("leaf candidates",len(candidates(mask)),"worst batches",direction_plan(d,args.rounds))
    print("recovered",resolve(mask,args.rounds,visit))
