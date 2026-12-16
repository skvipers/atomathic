"""Two local clocks, one in-flight request, no time stamp from the scheduler."""
import argparse
from collections import deque
import json
import random
from statistics import mean

from experiments.observers import causal
from experiments.observers import common
from experiments.observers.local_clock import Observer, forward, orbit

MODES = ("fair","queue","boost","out","back")
GAP = 4


def route(ports,a,b):
    # The experimenter provisions a path. Endpoints do not read its length.
    via = {a:None}
    todo = deque([a])
    while b not in via:
        v = todo.popleft()
        for u in ports[v]:
            if u not in via:
                via[u] = v
                todo.append(u)
    path = [b]
    while path[-1]!=a:
        path.append(via[path[-1]])
    return path[::-1]


def fit(rows):
    """Learn B = rate * A + offset from the messages visible to A."""
    x = [(s+e)/2 for s,_,e in rows]
    y = [b for _,b,_ in rows]
    mx,my = mean(x),mean(y)
    rate = sum((a-mx)*(b-my) for a,b in zip(x,y))/sum((a-mx)**2 for a in x)
    if rate<=0:
        return None
    return dict(rate=rate,offset=my-rate*mx)


def translate(b,model):
    return (b-model["offset"])/model["rate"] if model else None


class Local:
    def __init__(self,node,neighbors,threshold,initial):
        self.node = node
        self.neighbors = neighbors
        self.pick = Observer(len(neighbors),threshold)
        self.reading = initial

    def receive(self,outgoing):
        port = self.neighbors.index(outgoing)
        if self.pick.clock is None:
            self.pick.hear(port)
            return self.pick.clock is not None
        if port==self.pick.clock:
            self.reading += 1
        return False


def exchange(ports, path, seed, mode, rounds, threshold, offset):
    rng = random.Random(seed)
    a,b = path[0],path[-1]
    people = [Local(a,ports[a],threshold,0),Local(b,ports[b],threshold,offset)]
    A,B = people
    # A pulse carries its owner's colour. Pulses may cross without merging.
    active = [(who,(p.node,u)) for who,p in enumerate(people) for u in p.neighbors]
    queue = deque(range(len(active)))
    boost = None
    mail = -1
    waiting = False
    due = sent = None
    model = shared = None
    messages,truth,converted,tracked = [],[],[],[]

    def dispatch(direction):
        nonlocal pos,step,cost,remaining
        pos = 0 if direction==1 else len(path)-1
        step = direction
        cost = 4 if (direction,mode) in ((1,"out"),(-1,"back")) else 1
        remaining = cost
        queue.append(mail)

    def reply():
        nonlocal stamp,waiting
        waiting = False
        stamp = B.reading
        converted.append(translate(stamp,shared))
        tracked.append(translate(stamp,updated))
        truth.append(A.reading)  # External audit only, not sent to either observer.
        dispatch(-1)

    pos = step = cost = remaining = stamp = updated = None
    for _ in range(1500000):
        if mode in ("fair","boost"):
            index = rng.randrange(len(queue)+(boost is not None))
            if index==len(queue):
                index = queue.index(boost)
            queue[index],queue[0] = queue[0],queue[index]
        event = queue.popleft()
        if event != mail:
            queue.append(event)
            who,edge = active[event]
            person = people[who]
            v,u = forward(ports,edge)
            active[event] = who,(v,u)
            if v!=person.node:
                continue
            learned = person.receive(u)
            if who==1:
                if learned and mode=="boost":
                    boost = len(A.neighbors)+B.pick.clock
                if learned and waiting:
                    reply()
            elif learned or (due is not None and A.reading>=due):
                due = None
                sent = A.reading
                dispatch(1)
            continue

        remaining -= 1
        if remaining:
            queue.append(mail)
            continue
        pos += step
        if path[pos] not in (a,b):
            remaining = cost
            queue.append(mail)
        elif path[pos]==b:
            # Payload includes the fit and the last completed exchange's correction.
            shared = model
            if B.pick.clock is None:
                waiting = True
            else:
                reply()
        else:
            messages.append((sent,stamp,A.reading))
            if len(messages)==rounds:
                model = fit(messages)
            if model:
                updated = dict(rate=model["rate"],offset=stamp-model["rate"]*(sent+A.reading)/2)
            if len(messages)==2*rounds:
                break
            due = A.reading+GAP
    else:
        raise ArithmeticError("Превышен предел числа доставок.")

    clocks = []
    for p in people:
        loops = [orbit(ports,(p.node,u)) for u in p.neighbors]
        clocks.append(dict(node=p.node,counts=p.pick.counts,selected=p.pick.clock,
                           lengths=[len(loop)-1 for loop in loops],loop=loops[p.pick.clock]))
    target = (len(clocks[0]["loop"])-1)/(len(clocks[1]["loop"])-1)*(2 if mode=="boost" else 1)
    check = range(rounds,2*rounds)
    raw = mean(abs(messages[i][1]-truth[i]) for i in check)
    adjusted = mean(abs(converted[i]-truth[i]) for i in check) if model else None
    refreshed = mean(abs(tracked[i]-truth[i]) for i in check) if model else None
    return dict(clocks=clocks,messages=messages,converted=converted,audit=truth,
                tracked=tracked,model=model,target=target,raw=raw,adjusted=adjusted,refreshed=refreshed)


def experiment(size=81,a=0,b=None,seed=42,mode="fair",rounds=32,threshold=16,offset=0):
    causal.validate(size,seed,"random")
    if b is None:
        b = size-1
    if a==b or any(type(i) is not int or not 0<=i<size for i in (a,b)):
        raise ValueError("Выберите два разных узла сети.")
    if mode not in MODES or type(rounds) is not int or rounds not in (8,32,128):
        raise ValueError("Проверьте режим и число обменов.")
    if type(offset) is not int or abs(offset)>1000 or type(threshold) is not int or threshold not in (4,16,64):
        raise ValueError("Недопустимый сдвиг часов или порог.")
    net = causal.run(size,seed,"random")
    ports = net["portOrder"]
    path = route(ports,a,b)
    result = exchange(ports,path,seed,mode,rounds,threshold,offset)
    return dict(size=size,seed=seed,mode=mode,rounds=rounds,threshold=threshold,offset=offset,
                path=path,edges=net["edges"],**common.verify(size,net["edges"]),**result)


def twins():
    x = experiment(mode="out")
    y = experiment(mode="back",offset=len(x["path"])-1)
    if x["messages"]!=y["messages"] or x["audit"]==y["audit"]:
        raise ArithmeticError("Не удалось воспроизвести парный опыт.")
    return dict(first=x,second=y)


def study():
    records = []
    for mode in MODES:
        for seed in range(1,33):
            r = experiment(seed=seed,mode=mode)
            records.append(dict(mode=mode,seed=seed,target=r["target"],**r["model"],
                                raw=r["raw"],adjusted=r["adjusted"],refreshed=r["refreshed"]))
    pair = twins()
    return dict(size=81,a=0,b=80,rounds=32,threshold=16,offset=0,records=records,
                twins={key: {k:r[k] for k in ("mode","offset","messages","audit","model","adjusted")}
                       for key,r in pair.items()})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description="Сверка местных часов")
    parser.add_argument("--study",action="store_true")
    parser.add_argument("--mode",choices=MODES,default="fair")
    parser.add_argument("--size",type=int,default=81)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--a",type=int,default=0)
    parser.add_argument("--b",type=int)
    parser.add_argument("--rounds",type=int,default=32)
    parser.add_argument("--threshold",type=int,default=16)
    parser.add_argument("--offset",type=int,default=0)
    parser.add_argument("--out")
    args = vars(parser.parse_args())
    out = args.pop("out")
    data = study() if args.pop("study") else experiment(**args)
    if out:
        with open(out,"w",encoding="utf-8") as file:
            json.dump(data,file,ensure_ascii=False,indent=2)
    else:
        print(json.dumps(data))
