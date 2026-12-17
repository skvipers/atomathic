"""R784. Minimax and a checkable adaptive tree for zero, one or two errors."""
import argparse
from collections import Counter
import json

from ..paths import CERTIFICATES
from . import nested_pairs_check as check

PROGRAM = CERTIFICATES / "nested_pairs6.json"


def solve(depth,budget):
    """Build the whole strategy or return None if each possible root fails.

    A node is [T, match, mismatch]. A terminal is -(a*2n+b), with a=0
    for a singleton and a=b=0 for clean. The rows here come from R757.
    """
    if not 1<=depth<=6 or budget<0:
        raise ValueError("Use D=1..6 and a nonnegative budget")
    n = 1<<depth
    probes = [0]*(2*n)
    outcomes = []
    for row,(errors,v) in enumerate(check.cases(check.traces(depth))):
        packed = sum(j*(2*n)**i for i,j in enumerate(reversed(errors)))
        outcomes.append(-packed)
        while v:
            bit = v&-v
            probes[bit.bit_length()-1] |= 1<<row
            v ^= bit
    failed = set()

    def tree(group,left):
        count = group.bit_count()
        if count==1:
            return outcomes[group.bit_length()-1]
        if count>1<<left or (group,left) in failed:
            return None
        cuts = []
        for t in range(1,2*n):
            ones = (group&probes[t]).bit_count()
            large = max(ones,count-ones)
            if large<count and large<=1<<(left-1):
                cuts.append((large,t,ones==large))
        for _,t,first in sorted(cuts):
            one = group&probes[t]
            result = [t,None,None]
            for bit in (first,not first):
                child = tree(one if bit else group^one,left-1)
                if child is None:
                    break
                result[1+bit] = child
            else:
                return result
        # The independent native search uses bounded memory on the negative
        # case D=6. Eviction here also affects only the speed of the search.
        if len(failed)>=100000:
            failed.clear()
        failed.add((group,left))
        return None

    return tree((1<<len(outcomes))-1,budget)


def verify(depth,tree):
    """Recreate all discrepancies with the R757 inverse and check every path."""
    n = 1<<depth
    lengths = Counter()
    for errors,value in check.cases(check.traces(depth)):
        node = tree
        seen = set()
        while isinstance(node,list):
            t,no,yes = node
            if type(t) is not int or not 1<=t<2*n or t in seen:
                raise ValueError("Invalid or repeated query")
            seen.add(t)
            node = yes if value&(1<<t) else no
        expected = 0 if not errors else errors[-1]+(2*n*errors[0] if len(errors)==2 else 0)
        if type(node) is not int or node!=-expected:
            raise ValueError(("Wrong terminal",errors,node))
        lengths[len(seen)] += 1
    # Ensure no empty branches or hidden unreachable subtrees.
    if sum(count<<(max(lengths)-length) for length,count in lengths.items())!=1<<max(lengths):
        raise ValueError("Unreachable branch")
    return dict(sorted(lengths.items()))


def certificate():
    tree = solve(6,14)
    lengths = verify(6,tree)
    result = {"depth":6,"budget":14,"tree":tree}
    if max(lengths)!=result["budget"]:
        raise AssertionError(lengths)
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--certificate",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    if args.certificate:
        result = certificate()
        PROGRAM.write_text(json.dumps(result,separators=(",",":"))+"\n",encoding="utf-8",newline="\n")
        print("saved bytes",PROGRAM.stat().st_size)
    if args.check or args.certificate:
        result = json.loads(PROGRAM.read_text(encoding="utf-8"))
        print("leaf depths",verify(result["depth"],result["tree"]))
    else:
        for d in range(1,7):
            budget = 2*d+1+int(d>=5)
            if d==5 and solve(d,budget-1) is not None:
                raise AssertionError("Unexpected 11-check protocol")
            print(d,budget,verify(d,solve(d,budget)))
