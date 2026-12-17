"""R794. OR constraints on the 4,335 optimal first packets from R790."""
import argparse
from collections import Counter, defaultdict
from itertools import chain, combinations
from pathlib import Path
import subprocess

from . import nested_pair_lower as lower, nested_pair_optima as opt


# Packet indices in the sorted R790 certificate, starting at 1.
SHORT = (90,819,838,868,887,912,926,3782,4217,4218)
EIGHT = ((4,7),(6,14),(7,11),(5,13),(5,14),(4,14),(7,14),(6,15))
EXTRA = ((8,9),(8,63),(8,10))

# These two pass the gap bounds for K and P and every full d or clean branch.
# A complete search using --focus rules out each omission once full classes
# containing a K or P are required as well.
GAPS = (
    (3,6,8,9,11,12,13,14,18,31,42,53,69,76,119),
    (2,3,4,7,8,13,14,15,18,43,55,70,84,105),
)
FOCUSED_PAIRS = ((5,7),(6,10))

# These six pass every full d, clean, K or P branch. A common shifted
# sequence of 12 rows rules all of them out once all branches are required.
FOCUSED = (
    (3,6,7,8,11,12,13,14,17,31,41,48,58,66,74,84,121),
    (5,7,8,9,10,11,12,14,21,31,42,53,64,72,85,106),
    (2,3,5,6,11,12,13,14,16,31,40,50,58,67,77,87,121),
    (2,3,5,6,8,9,11,14,20,31,42,53,64,68,85,106),
    (4,7,8,9,10,11,13,14,20,31,42,53,64,71,85,106),
    (4,6,7,9,11,12,13,14,16,31,40,50,58,66,78,88,104),
)


def exceptions(masks):
    """For each pair, the bit set of packet indices omitting both registers."""
    masks = tuple(masks)
    if not masks:
        raise ValueError("Expected at least one packet")
    seen = [0]*128
    for i,mask in enumerate(masks):
        for t in opt.registers(mask):
            seen[t] |= 1<<i
    full = (1<<len(masks))-1
    return {(u,v):full^(seen[u]|seen[v]) for u,v in combinations(range(1,128),2)}


def mandatory(masks):
    return tuple(p for p,omissions in exceptions(masks).items() if not omissions)


def certificate(masks):
    """Verify coverage and the 8+2 lower bound for the shortest witness."""
    excluded = exceptions(masks)
    hits = tuple(p for p,omissions in excluded.items() if not omissions)
    witness = tuple(masks[i-1] for i in SHORT)
    if mandatory(witness)!=hits or len(witness)!=len(EIGHT)+2:
        raise AssertionError("Incomplete witness")
    used = 0
    for p in EIGHT:
        if not excluded[p] or used&excluded[p]:
            raise AssertionError(("Expected disjoint nonempty exceptions",p))
        used |= excluded[p]
    common = (1<<len(masks))-1
    for p in EXTRA:
        if not excluded[p] or used&excluded[p]:
            raise AssertionError(("Expected separate exceptions",p))
        common &= excluded[p]
    if common:
        raise AssertionError("One packet covers the three extra pairs")
    return witness


def _separates(rows,b):
    packet = opt.completion(rows,b)
    return (packet is not None and packet.bit_count()<=b and
            len({x&packet for x in rows})==len(rows))


def _families(col):
    early = [0]+[col[s-1]^col[s] for s in range(1,65)]
    cuts = [[col[32+v]^col[(96+v)%128] for v in range(33)]]
    for m in (2,4,8,16,32):
        cuts.append([col[2*m+v]^col[(3*m+v)%128] for v in range(m+1)])
    return early,cuts


def controls(hits,table):
    """Check all branches named by each relaxation against all 8129 rows."""
    col = table[:128]  # 0 followed by the 127 single flips
    early,cuts = _families(col)
    shifted = [col[i]^col[i+48] for i in range(43,55)]
    used = 0
    for i,(x,y) in enumerate(zip(shifted,shifted[1:]),43):
        d = x^y
        expected = opt.word((32+(i+48)%32,48+i,64+i))
        if d!=expected or d&used:
            raise AssertionError(("Shifted differences",i))
        used |= d

    result = []
    for packet in GAPS+FOCUSED:
        q = opt.word(packet)
        b = opt.COST-len(packet)
        missed = tuple(p for p in hits if not q&opt.word(p))
        groups = defaultdict(list)
        for row in table:
            groups[q&row].append(row)
        if any(max(Counter(q&x for x in seq).values())>b+1 for seq in cuts):
            raise AssertionError(("Failed a gap bound",packet))
        base = {q&x for x in early}
        if not all(_separates(groups[y],b) for y in base):
            raise AssertionError(("Failed an early branch",packet))
        targets = {q&x for x in chain.from_iterable(cuts)}-base
        if packet in GAPS:
            if not any(not _separates(groups[y],b) for y in targets):
                raise AssertionError(("Expected an impossible K or P branch",packet))
        else:
            if not all(_separates(groups[y],b) for y in targets):
                raise AssertionError(("Failed a K or P branch",packet))
            if q&used or b>=len(shifted)-1:
                raise AssertionError(("Shifted obstruction missing",packet))
        result.append((missed,len(base),len(base|targets)))
    if ({p for missed,_,_ in result[len(GAPS):] for p in missed}
            !=set(hits)-set(FOCUSED_PAIRS)):
        raise AssertionError("Unexpected omissions after the stronger check")
    if {p for missed,_,_ in result for p in missed}!=set(hits):
        raise AssertionError("Missing counterexample to the weak check")
    return result


def audit(executable,pair,first=1,last=25):
    """Replay each focused rejection after the early-branch tests."""
    if pair not in FOCUSED_PAIRS or not 1<=first<=last<opt.COST:
        raise ValueError("Expected a designated pair and valid second budgets")
    command = [str(Path(executable).resolve()),"--focus",*map(str,pair),"--audit",
               str(opt.COST),str(first),str(last)]
    output = subprocess.run(command,check=True,text=True,capture_output=True).stdout
    col = opt.physical_rows()[:128]
    early,cuts = _families(col)
    targets = set(early)|set(chain.from_iterable(cuts))
    count = Counter()
    processed = []
    seen = set()
    try:
        for line in output.splitlines():
            fields = line.split()
            if fields[0]=="reject":
                _,b,packet,answer = fields
                b = int(b)
                q = lower._unpack(int(packet,16))>>1
                y = lower._unpack(int(answer,16))>>1
                if (q in seen or q&opt.word(pair) or q.bit_count()+b!=opt.COST
                        or not first<=b<=last or not any(q&r==y for r in targets)):
                    raise AssertionError(("Invalid focused rejection",line))
                rows = list(lower._branch(col,q,y))
                if lower.splittable(rows,b):
                    raise AssertionError(("Feasible focused branch",line))
                seen.add(q)
                count[b] += 1
            elif fields[0]=="b":
                b = int(fields[1])
                processed.append(b)
                if count[b]!=int(fields[fields.index("adjacent")+1]):
                    raise AssertionError(("Missing focused rejections",line))
        if processed!=list(range(first,last+1)):
            raise AssertionError("Incomplete focused search")
        return dict(sorted(count.items()))
    finally:
        lower._possible.cache_clear()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true",help="Replay the 10 examples and 8 controls")
    parser.add_argument("--audit",type=Path,help="Recheck the focused C++ rejections")
    args = parser.parse_args()
    masks = opt.read_packets()
    hits = mandatory(masks)
    print("mandatory",hits)
    for k in sorted({mask.bit_count() for mask in masks}):
        rows = [mask for mask in masks if mask.bit_count()==k]
        fixed = {t for t,n in opt.frequencies(rows)[k].items() if n==len(rows)}
        pairs = mandatory(rows)
        rest = [p for p in pairs if not fixed.intersection(p)]
        print(k,"total",len(pairs),"without fixed",len(rest),rest)
    witness = certificate(masks)
    print("shortest witness",SHORT)
    if args.verify:
        print("witness branches, largest",opt.verify(witness))
        for row,summary in zip(GAPS+FOCUSED,controls(hits,opt.physical_rows())):
            print("control",row,"omissions, early and extended branches",summary)
    if args.audit:
        for pair in FOCUSED_PAIRS:
            print("confirmed rejections",pair,audit(args.audit,pair))
