"""What reaches vertex 6, with and without active probes."""
import json
import random
from collections import Counter
from functools import lru_cache
from statistics import median

from experiments.observers import causal
from experiments.observers import common
from experiments.models import emergence
from experiments.observers.local_clock import forward, orbit

ROOT = 5
BUDGETS = (1024, 16384, 131072)


@lru_cache(maxsize=4)
def network(size):
    return causal.run(size,42,"queue")["portOrder"]


def circuits(ports):
    return [orbit(ports,(ROOT,v)) for v in ports[ROOT]]


def listen(ports,seed,count=256,order="random"):
    """Read the actual circulating messages, recording scheduling only for audit."""
    rng = random.Random(seed)
    active = [(ROOT,v) for v in ports[ROOT]]
    trace,word,steps = [],[],[]
    while len(word)<count:
        i = rng.randrange(3) if order=="random" else len(trace)%3
        trace.append("ABC"[i])
        if i==2:
            steps.append(len(trace))
        active[i] = forward(ports,active[i])
        if active[i][0]==ROOT:
            word.append("ABC"[ports[ROOT].index(active[i][1])])
    return dict(word="".join(word),steps=steps,trace="".join(trace))


def races(ports,seed,rounds,order="random"):
    """A stops after two returns and C after one. Both then restart at home."""
    rng = random.Random(seed)
    bits = []
    for _ in range(rounds):
        edges = [(ROOT,ports[ROOT][i]) for i in (0,2)]
        left = [2,1]
        turn = 0
        while any(left):
            if all(left):
                i = rng.randrange(2) if order=="random" else turn%2
                turn += 1
            else:
                i = int(left[0]==0)
            edges[i] = forward(ports,edges[i])
            if edges[i][0]==ROOT:
                left[i] -= 1
                if not left[i] and left[1-i]:
                    bits.append(str(i))
    return "".join(bits)


def walk(ports,seed,beats):
    """Emit B for a three-hop clock and X whenever the probe lands at home."""
    rng = random.Random(seed)
    slots = [ns+[v]*(3-len(ns)) for v,ns in enumerate(ports)]
    pos = ROOT
    phase = ticks = 0
    word = []
    while ticks<beats:
        # Six equiprobable outcomes. Half serve B, half the three X ports.
        i = rng.randrange(6)
        if i<3:
            pos = slots[pos][i]
            if pos==ROOT:
                word.append("X")
        else:
            phase += 1
            if phase==3:
                word.append("B")
                phase = 0
                ticks += 1
    return "".join(word)


def estimate(word):
    visits = word.count("X")
    return 3*word.count("B")/visits if visits else None


def echo(ports):
    """One acknowledgement per newly marked vertex and one separator per layer."""
    children = {ROOT:None}
    depth = [0]*len(ports)

    def ask(v):
        if children[v] is None:
            children[v] = []
            for u in ports[v]:
                if u not in children:
                    children[u] = None
                    children[v].append(u)
                    # External verification only. The marks do not use distances.
                    depth[u] = depth[v]+1
                    yield "+"
        else:
            for u in children[v]:
                yield from ask(u)

    word = []
    while True:
        replies = list(ask(ROOT))
        word.extend(replies)
        word.append("|")
        if not replies:
            break
    return "".join(word),depth


def shells(word):
    # The final empty round is the stop marker. Include the listening node.
    return [1]+[len(layer) for layer in word.split("|")[:-2]]


def twins(link):
    """A hidden fork at node 1. Its tips either communicate or wait."""
    ports = [row[:] for row in network(27)]
    ports[0].append(27)
    ports.extend([[0,28,29],[27],[27]])
    if link:
        ports[28].append(29)
        ports[29].append(28)
    return ports


def experiment(size=81,seed=7,beats=16384,order="random"):
    causal.validate(size,seed,"random")
    if type(beats) is not int or beats not in BUDGETS or order not in ("random","queue"):
        raise ValueError("Проверьте длину записи и порядок передачи.")
    ports = network(size)
    paths = circuits(ports)
    edges = [(v,u) for v,ns in enumerate(ports) for u in ns if v<u]
    cells = common.verify(size,edges)["cells"]
    passive = listen(ports,seed,order=order)
    matches = [n for n in causal.SIZES if circuits(network(n))==paths and
               listen(network(n),seed,order=order)["word"]==passive["word"]]
    bits = races(ports,seed,4096,order)
    record = walk(ports,seed,beats)
    code,depth = echo(ports)
    counts = shells(code)
    if depth!=emergence.distances(ports,ROOT) or sum(counts)!=size:
        raise ArithmeticError("Нарушена проверка слоёв.")
    return dict(size=size,seed=seed,order=order,beats=beats,cells=cells,edges=edges,
                paths=paths,covered=len(set().union(*paths)),matches=matches,passive=passive,
                bits=bits,walk=record,estimate=estimate(record),echo=code,depth=depth,shells=counts)


def study(trials=16):
    ports = network(27)
    steps = listen(ports,7,30000)["steps"]
    gaps = [b-a for a,b in zip([0]+steps,steps)]
    bits = races(ports,7,65536)
    outcomes = []
    for n in causal.SIZES:
        rows = [walk(network(n),s,BUDGETS[-1]) for s in range(1,trials+1)]
        for budget in BUDGETS:
            estimates = []
            for row in rows:
                # The last symbol of every prefix is a B.
                prefix = "B".join(row.split("B",budget)[:budget])+"B"
                estimates.append(estimate(prefix))
            values = [x for x in estimates if x is not None]
            outcomes.append(dict(size=n,beats=budget,estimates=estimates,median=median(values),
                                 medianRelativeError=median(abs(x/n-1) for x in values)))
    a,b = twins(False),twins(True)
    equal = (circuits(a)==circuits(b) and echo(a)[0]==echo(b)[0] and
             all(walk(a,s,16384)==walk(b,s,16384) for s in range(1,trials+1)))
    return dict(seed=7,gaps=sorted(Counter(gaps).items()),meanGap=sum(gaps)/len(gaps),
                races=len(bits),ones=bits.count("1"),seeds=[1,trials],results=outcomes,
                twinsEqual=equal)


if __name__=="__main__":
    print(json.dumps(study(),indent=2))
