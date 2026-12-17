"""Bounded diagnosis and depth experiments for the tape laboratory."""
import json
from collections import defaultdict
from functools import lru_cache
from random import Random

from . import nested_depth_blocks as blocks, nested_depth_memory as memory
from . import nested_observer as observer
from . import nested_noisy_threshold as noisy, nested_pairs as pairs
from . import nested_pair_access as access, nested_pair_blocked as blocked
from . import nested_pair_optima as opt, nested_pairs_check as controls
from . import nested_pair_batches as batches, nested_pair_search as search
from .nested_frontier import Frontier, hardest
from .nested_damage import counts, peak


def window(depth=40,focus="seven",target=""):
    """Stringify all large counters so the browser never rounds an index."""
    if type(depth) is not int or not 3<=depth<=128:
        raise ValueError("Глубина должна быть целым числом от 3 до 128.")
    n = 1<<depth
    size = 2*n-1
    worst = hardest(depth)
    choices = {"seven":(7*size+11)//12, "two":(2*size+2)//3,
               "worst":worst.intervals[0][0], "half":n}
    if focus=="custom":
        if not isinstance(target,str) or not 1<=len(target)<=40 or not target.isascii() or not target.isdigit():
            raise ValueError("Задайте порог в битах целым неотрицательным числом.")
        center = int(target)
        if center>size:
            raise ValueError(f"Для этой глубины порог не может превышать {size}.")
    elif isinstance(focus,str) and focus in choices:
        center = choices[focus]
    else:
        raise ValueError("Неизвестный способ выбора порога.")
    lo,hi = max(0,center-12),min(size,center+12)
    rows = []
    for t in range(lo,hi+1):
        f = Frontier(depth,t)
        rows.append(dict(t=str(t),cost=str(f.cost),adaptive=f.cost.bit_length(),states=f.states))
    stops = []
    for t,label in sorted({lo:"Начало",hi:"Конец",center-1:"−1 бит",center+1:"+1 бит",center:"Центр"}.items()):
        if lo<=t<=hi:
            stops.append([t-lo,label])
    return dict(config=dict(mode="frontier",depth=depth,focus=focus,center=str(center)),
                size=str(size),peak=str(peak(depth)),worst=str(worst.cost),rows=rows,
                max=len(rows)-1,focus=center-lo,stops=stops)


def _integer(value,low,high):
    if type(value) is not int or not low<=value<=high:
        raise ValueError(f"Нужно целое число в диапазоне от {low} до {high}.")


def verdict(error=86,lie=5,threshold=84,rounds=3):
    """R779. Record the optimized batches without giving the policy the lie index."""
    _integer(error,0,127)
    _integer(lie,0,24)
    _integer(threshold,1,84)
    _integer(rounds,1,7)
    index = Frontier(6,threshold)
    packets = []
    used = 0

    def probe(leaves):
        nonlocal used
        packets.append(leaves)
        out = []
        for s in leaves:
            used += 1
            out.append(int(s<=error<s+64)^(used==lie))
        return out

    answer = noisy.diagnose(index,rounds,probe)
    actual = sum(counts(6,error)[1:]) if error else 0
    budget = noisy.cost(index.cost,rounds)
    if answer!=(actual>=threshold) or used>budget or len(packets)>rounds:
        raise AssertionError("Inconsistent threshold policy")
    return dict(batches=packets,answer=answer,threshold=threshold,budget=budget,
                boundaries=index.cost,rounds=rounds)


@lru_cache(maxsize=1)
def _policy():
    return json.loads(search.PROGRAM.read_text(encoding="utf-8"))["tree"]


def pair_trace(first=13,second=77,strategy="leaves"):
    """D=6. Expose which physical registers were checked in each batch."""
    _integer(first,0,127)
    _integer(second,0,127)
    if first==second and first:
        raise ValueError("Выберите два разных номера показаний.")
    errors = tuple(sorted(j for j in (first,second) if j))
    packets = []

    def probe(registers):
        packets.append(registers)
        return [pairs.response(64,t,errors) for t in registers]

    if strategy=="leaves":
        mask = probe(tuple(range(64,128)))
        found = pairs.resolve(mask,6,probe)
        budget = 70
    elif strategy=="adaptive":
        node = _policy()
        while isinstance(node,list):
            t = node[0]
            node = node[1+probe((t,))[0]]
        found = tuple(j for j in divmod(-node,128) if j)
        budget = 14
    elif strategy=="batch":
        found = batches.locate(6,2,probe)
        budget = batches.budget(6,2)
    elif strategy=="fixed":
        found = batches.locate(6,1,probe)
        budget = 96
    elif strategy in ("count","detect"):
        probe(tuple(pairs.fixed(6,strategy)))
        budget = len(packets[0])
        found = None  # The browser checks the requested property on all survivors.
    else:
        raise ValueError("Неизвестный способ сверки.")
    if found is not None and found!=errors or sum(map(len,packets))>budget:
        raise AssertionError("Inconsistent two-error policy")
    return dict(batches=packets,errors=errors,strategy=strategy,budget=budget)


@lru_cache(maxsize=1)
def _catalog():
    return opt.read_packets()


@lru_cache(maxsize=1)
def _answers():
    # Translate the R757 decoder's one-based bits to R790 packet masks.
    return tuple((errors,value>>1) for errors,value in controls.cases(controls.traces(6)))


@lru_cache(maxsize=128)
def _full_branch(mask,budget):
    """Return an actual branch attaining the worst cost of this first packet."""
    groups = defaultdict(list)
    for errors,row in _answers():
        groups[row&mask].append((errors,row))
    remaining = budget-mask.bit_count()
    # In the shifted pairs (k,k+64), successive answers often force one
    # register each. Try these easy-to-interpret branches first.
    def priority(group):
        return (all(len(e)==2 and e[1]-e[0]==64 for e,_ in group),len(group))

    for group in sorted(groups.values(),key=priority,reverse=True):
        if len(group)<=remaining:
            continue
        rows = [row for _,row in group]
        second = opt.completion(rows,remaining)
        if second is None or second&mask or len({row&second for row in rows})!=len(rows):
            raise AssertionError("Invalid second packet")
        if second.bit_count()==remaining:
            return group[0][0],(tuple(opt.registers(mask)),tuple(opt.registers(second)))
    raise AssertionError("No branch attains this budget")


def access_trace(first=4,second=5,duration="first",rank=1):
    """R804–805. Temporarily blocked first packet or permanent erasure."""
    _integer(first,1,127)
    _integer(second,1,127)
    _integer(rank,1,len(_catalog()))
    if first==second or duration not in ("first","always"):
        raise ValueError("Укажите два разных эталона и срок недоступности.")
    lost = tuple(sorted((first,second)))
    forbidden = opt.word(lost)
    allowed = [(i,mask) for i,mask in enumerate(_catalog(),1) if not mask&forbidden]
    cost = 26 if allowed else 27
    conflict = access.collision(6,lost)
    plan_id = None
    if duration=="first":
        if allowed:
            _integer(rank,1,len(allowed))
            plan_id,mask = allowed[rank-1]
        else:
            mask = opt.word(blocked.fallback(*lost))
        errors,packets = _full_branch(mask,cost)
        budget = cost
    elif conflict:
        # Show all surviving bits as an impossibility witness, not a strategy.
        packets = (tuple(t for t in range(1,128) if t not in lost),)
        errors,budget = conflict[0],None
    else:
        packets = (access.packet(6,lost),)
        errors,budget = (32,96),96
    return dict(strategy="access",batches=packets,budget=budget,errors=errors,
                unavailable=lost,duration=duration,temporary=cost,conflict=conflict,
                matches=len(allowed),catalog=len(_catalog()),planId=plan_id)


CHANNELS = {"clean":(0,0,0),"loss":(1,0,0),"flip":(0,1,0),
            "insert":(0,0,1),"mixed":(1,1,1)}


def depth_trace(maximum=7,depth=4,channel="clean",sample=0,segments=False):
    """R795, R811. Replay the very same received window with different ordering."""
    _integer(maximum,2,10)
    _integer(depth,1,maximum)
    _integer(sample,0,65535)
    if type(segments) is not bool or not isinstance(channel,str) or channel not in CHANNELS:
        raise ValueError("Неизвестный режим передачи.")
    c = memory.Counter(maximum,*CHANNELS[channel])
    ordered,shuffled = memory.Checkpoints(c),memory.Shuffled(c)
    rng = Random(sample)
    p = observer.period(depth)
    word = bytearray(p)
    weight = rng.randrange(1,p,2) if sample else min(p-1,5)
    for pos in rng.sample(range(p),weight):
        word[pos] = 1
    tree = observer.from_word(word)
    data = bytearray(observer.observe(tree,c.emitted))
    # Spend the full budget. For the default example, remove a 1.
    if c.losses:
        data.pop(rng.randrange(len(data)) if sample else data.index(1))
    if c.flips:
        data[rng.randrange(len(data))] ^= 1
    if c.insertions:
        data.insert(rng.randrange(len(data)+1),rng.randrange(2))
    mixed = data.copy()
    rng.shuffle(mixed)
    cuts = [ordered.cut(j) for j in range(1,maximum+1)]
    if segments:
        start = 0
        for end in cuts:
            chunk = data[start:end]
            rng.shuffle(chunk)
            data[start:end] = chunk
            start = end
    if (len(data)!=c.received or ordered.read(data)!=depth or shuffled.read(mixed)!=depth
            or c.depth(sum(mixed))!=depth):
        raise AssertionError("Incorrect depth diagnosis")
    config = dict(mode="memory",maximum=maximum,depth=depth,channel=channel,
                  sample=sample,segments=segments)
    return dict(config=config,cuts=cuts,ordered="".join(map(str,data)),mixed="".join(map(str,mixed)),
                copies=c.copies,losses=c.losses,flips=c.flips,insertions=c.insertions,
                sent=c.emitted,period=p,weight=weight,states=[ordered.states,shuffled.states],
                max=c.received,focus=c.received,stride=max(1,c.received//80),
                stops=[[0,"Старт"],*[[v,"Шаг "+str(v)] for v in cuts[:-1]],
                       [c.received-1,"До ответа"],[c.received,"Ответ"]])


@lru_cache(maxsize=1)
def _layers():
    return tuple(blocks.layers())


def block_trace(depth=39,sample=0):
    """R814. Two realizable histories sharing all but the last input bit."""
    _integer(depth,1,39)
    _integer(sample,0,65535)
    rng = Random(sample)
    if depth<=35:
        # A period of odd weight repeated a whole number of times per block.
        w = rng.randrange(1,2<<depth,2)
        weights = [w<<(35-depth)]*32
    else:
        # One period spans this many blocks. Any odd total is realizable.
        k = 1<<(depth-35)
        period = [rng.randrange(1<<36) for _ in range(k)]
        if sum(period)%2==0:
            period[-1] ^= 1
        weights = period*(32//k)
    state = blocks.START
    rows = [dict(code=0,tag=0,weight=0,capacity=1,available=1,parity=0)]
    for i,(w,(inside,labels)) in enumerate(zip(weights,_layers()),1):
        state = blocks.accumulate(i,state,w)
        if i==32:
            # There is at least one zero. Put it at the very end. Toggling
            # this bit gives an odd total and hence a valid depth-40 word.
            rows.append(dict(code=inside.index(state),tag=state[0],weight=w,
                             capacity=len(inside),available=len(inside),parity=state[2]))
            other = blocks.close(i,blocks.accumulate(i,state,1))
            twin = dict(code=labels.index(other),tag=other[0],weight=w+1,
                        capacity=len(inside),available=len(labels),parity=other[2])
        state = blocks.close(i,state)
        if len(labels)>128 or len(inside)>128:
            raise AssertionError("State does not fit in seven bits")
        rows.append(dict(code=labels.index(state),tag=state[0],weight=w,capacity=len(inside),
                         available=len(labels),parity=state[2]))
    if (state[0]!=depth or twin["tag"]!=40 or
            sum(weights)%(1<<(41-depth))!=1<<(40-depth)):
        raise AssertionError("Unexpected depth")
    return dict(config=dict(mode="blocks",depth=depth,sample=sample),rows=rows,twin=twin,
                max=33,focus=32,stops=[[0,"Старт"],[1,"Первый"],[16,"Половина"],
                                      [30,"После 30"],[32,"За бит до конца"],[33,"Ответ"]])
