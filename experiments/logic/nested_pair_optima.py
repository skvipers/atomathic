"""R790. Count optimal first batches and independently construct their completions.

All bit masks here put the one-based register T in bit T-1. The certificate
itself stores the register numbers, ordered by packet size and by the list.
"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import chain, combinations
import json
from pathlib import Path
from random import Random
import subprocess

from ..paths import CERTIFICATES, TRIALS
from . import nested_decode as decoder, nested_decode_check as direct
from .nested_pair_lower import profiles


PACKETS = CERTIFICATES/"nested_pair_optima.json"
FREQUENCIES = TRIALS/"nested_pair_frequencies.csv"
COST = 26
DEPTH = 6
N = 1<<DEPTH
FULL = (1<<(2*N-1))-1


def registers(mask):
    if not 0<=mask<=FULL:
        raise ValueError("Invalid register mask")
    while mask:
        bit = mask&-mask
        yield bit.bit_length()
        mask ^= bit


def word(packet):
    if (not packet or any(type(t) is not int or not 1<=t<2*N for t in packet)
            or list(packet)!=sorted(set(packet))):
        raise ValueError("A packet must list distinct registers T in increasing order")
    return sum(1<<(t-1) for t in packet)


def ordered(masks):
    return tuple(sorted(masks,key=lambda x:(x.bit_count(),tuple(registers(x)))))


def read_packets(path=PACKETS):
    masks = tuple(word(packet) for packet in json.loads(path.read_text(encoding="utf-8")))
    if not masks or ordered(set(masks))!=masks:
        raise ValueError("Duplicate, missing or unordered first packets")
    return masks


def _profile(mask):
    upper = (mask&((1<<31)-1)).bit_count()
    final = ((mask>>31)&0xffffffff).bit_count()
    leaves = (mask>>63).bit_count()
    return COST-mask.bit_count(),upper,final,leaves


def import_runs(chunks):
    """Read disjoint --list 26 [first_b last_b] runs. Validate all profiles."""
    expected = {(b,a,f,l) for b,a,l,f in profiles(COST)}
    covered = set()
    packets = set()
    for chunk in chunks:
        lines = chunk.splitlines()
        if not lines or not lines[0].startswith(f"cost {COST} b "):
            raise ValueError("Expected output of --list 26")
        lo,hi = map(int,lines[0].split()[-1].split(".."))
        span = set(range(lo,hi+1))
        if not span or not 1<=lo<=hi<COST or span&covered:
            raise ValueError("Overlapping or invalid second-budget ranges")
        covered.update(span)
        by_profile = Counter()
        by_budget = Counter()
        announced = set()
        done = set()
        for line in lines[1:-1]:
            fields = line.split()
            if not fields:
                raise ValueError("Unexpected empty output line")
            if fields[0]=="packet":
                _,b,hexword = fields
                mask = int(hexword,16)
                profile = _profile(mask)
                if (not 0<mask<=FULL or mask in packets or int(b) not in span or
                        profile in announced or int(b) in done or
                        profile[0]!=int(b) or profile not in expected):
                    raise ValueError(("Invalid packet",line))
                packets.add(mask)
                by_profile[profile] += 1
                by_budget[int(b)] += 1
            elif fields[0]=="profile":
                *key,count = map(int,fields[1:])
                profile = tuple(key)
                if profile in announced or profile[0] in done or count!=by_profile[profile]:
                    raise ValueError(("Invalid profile count",line))
                announced.add(profile)
            elif fields[0]=="b":
                b = int(fields[1])
                if b in done or int(fields[-1])!=by_budget[b]:
                    raise ValueError(("Invalid second-budget count",line))
                done.add(b)
            else:
                raise ValueError(("Unexpected output line",line))
        if (announced!={p for p in expected if p[0] in span} or done!=span or
                not lines[-1].startswith("total ") or
                int(lines[-1].split()[-1])!=sum(by_budget.values())):
            raise ValueError("Incomplete native enumeration")
    if covered!=set(range(1,COST)):
        raise ValueError("Missing second budgets")
    return ordered(packets)


def physical_rows():
    """Corrupt each possible set on one nonzero physical tape and replay R757."""
    bits = Random(790).choices((0,1),k=3*N-2)
    d,l,record = direct.direct(DEPTH,bits[:N-1],bits[N-1:2*N-2],bits[2*N-2:])
    original = d+l
    out = []
    for i,j in chain([(0,0)],combinations(range(2*N),2)):
        changed = record.copy()
        if i:
            changed[i-1] ^= 1
        if j:
            changed[j-1] ^= 1
        directions,leaves = decoder.state(changed)
        diff = direct.xor(directions+leaves,original)
        out.append(sum(bit<<k for k,bit in enumerate(diff[1:])))
    if len(set(out))!=2*N*N-N+1 or out[0]:
        raise AssertionError("Invalid physical replay")
    return tuple(out)


@lru_cache(maxsize=16384)
def _cover(clauses,remaining):
    """Choose one register per uncovered difference. Return an explicit witness."""
    if not clauses:
        return 0
    if not remaining:
        return None
    choices = []
    first = clauses[0]
    while first:
        bit = first&-first
        choices.append((sum(bool(c&bit) for c in clauses),bit))
        first ^= bit
    for _,bit in sorted(choices,reverse=True):
        rest = tuple(c for c in clauses if not bit&c)
        witness = _cover(rest,remaining-1)
        if witness is not None:
            return bit|witness
    return None


def completion(rows,b):
    """Compute one static second packet for a class of distinct physical rows."""
    if b<0 or len(set(rows))!=len(rows):
        return None
    if len(rows)<=b+1:
        # Keep previous projected rows distinct. The next row can collide
        # with at most one of them, so a single additional bit suffices.
        selected = 0
        for i,row in enumerate(rows):
            for j in range(i):
                d = rows[j]^row
                if not d&selected:
                    selected |= d&-d
                    break
        return selected
    differences = sorted({x^y for x,y in combinations(rows,2)},
                         key=lambda mask:(mask.bit_count(),mask))
    minimal = []
    for d in differences:
        if not any((c&d)==c for c in minimal):
            minimal.append(d)
    return _cover(tuple(minimal),b)


def verify_first(mask,table):
    """Replay the actual replies on all versions, including singleton classes."""
    b = COST-mask.bit_count()
    if not 0<mask<=FULL or b<=0:
        raise ValueError("Expected a nonempty first packet and positive second budget")
    groups = defaultdict(list)
    for row in table:
        groups[mask&row].append(row)
    worst = 0
    for response,rows in groups.items():
        if len(rows)==1:
            continue
        extra = completion(rows,b)
        if (extra is None or extra&mask or extra.bit_count()>b or
                len({row&extra for row in rows})!=len(rows)):
            raise AssertionError(("Invalid second packet",tuple(registers(mask)),response))
        worst = max(worst,extra.bit_count())
    if worst!=b:
        raise AssertionError(("Unexpected improvement on R789",worst,b))
    return len(groups),max(map(len,groups.values()))


def verify(masks):
    """Number of nonempty branches and largest branch, grouped by first size."""
    table = physical_rows()
    branches,largest = Counter(),Counter()
    try:
        for mask in masks:
            size = mask.bit_count()
            count,maximum = verify_first(mask,table)
            branches[size] += count
            largest[size] = max(largest[size],maximum)
        return dict(sorted(branches.items())),dict(sorted(largest.items()))
    finally:
        _cover.cache_clear()


def frequencies(masks):
    counts = defaultdict(Counter)
    for mask in masks:
        counts[mask.bit_count()].update(registers(mask))
    return {k:counts[k] for k in sorted(counts)}


def frequency_csv(masks):
    counts = frequencies(masks)
    lines = ["T,total,"+",".join(f"k{k}" for k in counts)]
    for t in range(1,2*N):
        row = [group[t] for group in counts.values()]
        lines.append(",".join(map(str,[t,sum(row),*row])))
    return "\n".join(lines)+"\n"


def describe(masks):
    counts = frequencies(masks)
    by_size = Counter(x.bit_count() for x in masks)
    for k,c in [*counts.items(),(0,sum(counts.values(),Counter()))]:
        size = by_size[k] if k else len(masks)
        label = f"{k}+{COST-k}" if k else "all"
        fixed = [t for t in sorted(c) if c[t]==size]
        print(label,"packets",size,"used",len(c),"mandatory",fixed)
        print("top",sorted(c.items(),key=lambda z:(-z[1],z[0]))[:10])
    print("never",sorted(set(range(1,2*N))-c.keys()))
    print("b, upper, final, leaf, count")
    for profile,count in sorted(Counter(map(_profile,masks)).items()):
        print(*profile,count)


def _read_run(path):
    # Windows PowerShell redirects native output to UTF-16 by default.
    raw = path.read_bytes()
    return raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig")


def save(masks):
    lines = [json.dumps(list(registers(mask)),separators=(",",":")) for mask in masks]
    PACKETS.write_text("[\n"+",\n".join(lines)+"\n]\n",encoding="utf-8")
    FREQUENCIES.write_text(frequency_csv(masks),encoding="utf-8")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--search",type=Path,help="Run the compiled --list 26 search")
    source.add_argument("--runs",type=Path,nargs="+",help="Use completed --list 26 outputs")
    parser.add_argument("--verify",action="store_true",help="Construct every second packet")
    parser.add_argument("--save",action="store_true",help="Verify then save the computed tables")
    args = parser.parse_args()
    if args.search:
        search = subprocess.run([str(args.search.resolve()),"--list","26"],
                                check=True,text=True,capture_output=True)
        masks = import_runs([search.stdout])
    elif args.runs:
        masks = import_runs(_read_run(path) for path in args.runs)
    else:
        if args.save:
            parser.error("--save needs a completed enumeration")
        masks = read_packets()
    describe(masks)
    if args.verify or args.save:
        print("branches, largest by first size",verify(masks))
    if args.save:
        save(masks)
    elif read_packets()!=masks or FREQUENCIES.read_text(encoding="utf-8")!=frequency_csv(masks):
        raise AssertionError("Saved tables disagree with recomputation")
