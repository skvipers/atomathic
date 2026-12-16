"""One fixed pair projection, one full cycle, and geometric contacts."""
from functools import lru_cache
from itertools import product
from math import comb
import json

from experiments.observers import causal
from experiments.models import worlds


@lru_cache(maxsize=1)
def projections():
    """Exhaustive local proof over three pairs, independent of the initial state."""
    triples = list(product(range(4), repeat=3))
    matches = []
    for first,second in product(worlds.MAPS, repeat=2):
        a,b = (list(map(int, "0"+m)) for m in (first,second))
        def join(left,right):
            return b[2*(a[left]&1) + (a[right]>>1)]
        out = [2*(join(l,c)&1) + (join(c,r)>>1) for l,c,r in triples]
        for bits in product(range(2),repeat=3):
            if not any(bits):
                continue
            f = (0,)+bits
            for side in (0,2):
                if all(f[y] == f[t[1]] ^ f[t[side]] for t,y in zip(triples,out)):
                    matches.append(dict(code=first+"-"+second, view="".join(map(str,f)),
                                        side="left" if side==0 else "right"))
    return matches


def project(code, view, side, height, raw=None):
    """Run the actual pair automaton with an isolated pair visible as 1."""
    seed = format(view.index("1"),"02b")
    margin = 2*height
    points = set()
    for t,state in enumerate(worlds.line(code,seed,height-1)):
        for i in range(-t,t+1):
            pair = (state >> (margin+2*i)) & 3
            key = (pair>>1)+2*(pair&1)
            k = i if side=="left" else -i
            if raw is not None and key:
                raw.append((k,t,key))
            if view[key] == "1":
                points.add((k,t))
    return points


def address(v,level):
    """A ternary digit chooses one of (0,0), (0,1), (1,1) per binary place."""
    k = t = 0
    for bit in range(level):
        v,d = divmod(v,3)
        k |= (d==2)<<bit
        t |= (d!=0)<<bit
    return k,t


def contacts(points):
    ids = {p:i for i,p in enumerate(points)}
    return {tuple(sorted((i,ids[q]))) for i,(k,t) in enumerate(points)
            for q in ((k+1,t),(k,t+1),(k+1,t+1)) if q in ids}


def differences(height):
    """Keep the original cell index and output tick, including the last extra tick."""
    a,b = (worlds.line(code,"1",height) for code in ("033-130","033-132"))
    margin = 2*height+2
    result = set()
    for tick,(x,y) in enumerate(zip(a,b)):
        delta = x^y
        while delta:
            bit = delta & -delta
            result.add((bit.bit_length()-1-margin,tick))
            delta ^= bit
    return result


def verify(size, edges):
    level = causal.SIZES.index(size)+3
    height = 1<<level
    coords = [address(i,level) for i in range(size)]
    pascal = {(k,t) for t in range(height) for k in range(t+1) if comb(t,k)%2}
    lattice = contacts(coords)
    marks = differences(height)
    index = {p:i for i,p in enumerate(coords)}
    diagonal = {(i,j) for i,j in lattice if coords[i][1]!=coords[j][1]}
    restored = {tuple(sorted((index[x//2,t-1],index[x//2+1,t-1]))) for x,t in marks if x%2}
    actual = set(edges)
    if not (len(pascal)==size and set(coords)==pascal==project("033-130","0011","left",height)
            and len(restored)==len(marks) and restored==actual-diagonal and lattice==actual):
        raise ArithmeticError("Геометрия не совпала с независимым построением.")
    return dict(cells=[(2*k,t) for k,t in coords], horizontal=len(restored),
                diagonal=len(diagonal), height=height)


def experiment(size=243,code="033-130"):
    causal.validate(size,42,"random")
    rules = projections()
    rule = next((r for r in rules if r["code"]==code),None)
    if rule is None:
        raise ValueError("Выберите мир из списка.")
    edges = causal.run(size,42,"random")["edges"]
    data = verify(size,edges)
    raw = []
    if project(**rule,height=data["height"],raw=raw)!={(x//2,t) for x,t in data["cells"]}:
        raise ArithmeticError("Проекция не совпала.")
    return dict(size=size,edges=edges,raw=raw,rule=rule,codes=[r["code"] for r in rules],
                marks=sorted(differences(data["height"]),key=lambda p:(p[1],p[0])),**data)


def certificate():
    rules = projections()
    networks = []
    for size in causal.SIZES:
        edges = causal.run(size,42,"random")["edges"]
        data = verify(size,edges)
        cells = {(x//2,t) for x,t in data.pop("cells")}
        for rule in rules:
            if project(**rule,height=data["height"]) != cells:
                raise ArithmeticError(rule)
        networks.append(dict(size=size,edges=len(edges),**data))
    return dict(worlds=len(worlds.MAPS)**2, triples=64, projections=rules, networks=networks)


if __name__ == "__main__":
    print(json.dumps(certificate(),indent=2))
