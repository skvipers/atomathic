"""R804. Two registers unavailable only during the first batch, D = 6."""
from collections import Counter, defaultdict

from . import nested_pair_hits as hits, nested_pair_optima as opt


# One-based register numbers T. The order of the plans is A, B, C.
PACKETS = (
    (2,3,9,10,11,12,13,14,16,31,43,55,67,79,92,120),
    (2,3,6,7,8,10,13,15,20,31,43,55,67,77,94,121),
    (2,4,5,7,8,9,11,14,18,42,54,63,71,92,110,122),
)
SECOND = 11
BLOCKED = {
    # Both A and B omit (4,5). B has the smaller largest class.
    (4,5):1, (4,6):0, (4,8):0, (4,12):1,
    (5,6):0, (5,7):0, (5,8):0, (5,9):1, (6,10):2,
}


def fallback(u,v):
    """Return a 16+11 first packet, or None when an R790 optimum works."""
    if any(type(t) is not int or not 1<=t<=127 for t in (u,v)) or u==v:
        raise ValueError("Expected distinct register numbers from 1 through 127")
    index = BLOCKED.get((min(u,v),max(u,v)))
    return PACKETS[index] if index is not None else None


def verify_packet(packet,table):
    """Construct one fixed suffix of queries per possible first answer."""
    first = opt.word(packet)
    if len(packet)!=16 or len(table)!=8129 or len(set(table))!=len(table):
        raise ValueError("Expected 16 first registers and all 8129 distinct histories")
    groups = defaultdict(list)
    for row in table:
        groups[row&first].append(row)
    sizes = Counter()
    for answer,rows in groups.items():
        second = opt.completion(rows,SECOND)
        if (second is None or second&first or second.bit_count()>SECOND or
                len({row&second for row in rows})!=len(rows)):
            raise AssertionError(("Invalid second batch",packet,answer))
        sizes[second.bit_count()] += 1
    return len(groups),max(map(len,groups.values())),dict(sorted(sizes.items()))


def verify():
    """Check all blocked pairs against R790 and all fallback branches via R757."""
    cases = hits.exceptions(opt.read_packets())
    for pair,options in cases.items():
        packet = fallback(*pair)
        if ((packet is None)!=bool(options) or
                packet is not None and not set(pair).isdisjoint(packet)):
            raise AssertionError(("Wrong fallback",pair))
    if len(cases)!=8001 or sum(not choices for choices in cases.values())!=9:
        raise AssertionError("Unexpected count of blocked pairs")
    table = opt.physical_rows()
    return tuple(verify_packet(packet,table) for packet in PACKETS)


if __name__=="__main__":
    results = verify()
    print("first-register pairs / cost 26 / cost 27",8001,8001-len(BLOCKED),len(BLOCKED))
    for i,(count,largest,sizes) in enumerate(results):
        print("ABC"[i],"assigned",sorted(p for p,j in BLOCKED.items() if j==i))
        print("first",PACKETS[i],"branches",count,"largest",largest,"second sizes",sizes)
