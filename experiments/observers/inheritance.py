"""Two successive observers, a fixed port graph and an internal law switch (R208–212)."""
from functools import lru_cache
from itertools import product
from threading import Lock

from experiments.paths import TRIALS
from experiments.logic import branch
from experiments.logic import fib_reader
from experiments.logic import fibonacci as fib
from experiments.observers import researcher as first
from experiments.logic.tape_rules import splice, sweep_network
from experiments.observers import witness

DATA = TRIALS / 'inheritance_trials.json'
HALF = first.STEPS
STEPS = 2*HALF
STRIDE = fib.STRIDE + 5*8
TICK = 4*STRIDE
SPAN = STEPS*TICK
PLAN = HALF+first.WATCH
ANSWER = PLAN+4
REG = (('',6),('law.',2),('mail.',4),('new.',4),('try.',1),('end.',4))
NREAD = len(REG)
NSLOTS = STEPS+HALF


def word(*bits):
    return ''.join(str(int(b)) for b in bits)


def fresh_book():
    """Only two parity bits from the sender and ten new high bits from B."""
    leaves = {}
    for a,b,minus in first.STARTS:
        s = witness.signals(2,a,b,first.WATCH,minus)[0]
        blind = (a|b)&1 == 0
        # The high bits of the start are needed only to interpret an active trial.
        value = word(blind,minus and not blind,(a>>1)*blind,(b>>1)*blind)
        for i in range(-1,len(s)):
            received = s if i<0 else s[:i]+str(1-int(s[i]))+s[i+1:]
            key = word(a&1,b&1)+received
            if leaves.setdefault(key,value) != value:
                raise ValueError('Ambiguous evidence')
    return leaves


def trigger_book():
    return {word(blind,p,m,audit):word(blind and (audit or p==m))
            for blind,p,m,audit in product(range(2),repeat=4)}


def conclusion_book():
    result = {}
    for flags in product(range(2),repeat=10):
        blind,minus,x,y,active,p,m,*bits = flags
        if not blind and (active or x or y) or blind and (minus or (not active and p==m)):
            continue
        if active:
            minus = sum(u!=v for u,v in zip(bits,(x,y,x^y^1))) >= 2
        if blind and not active:
            minus = m
        # Law, witnessed change, and status of the transmitted code.
        result[word(*flags)] = word(not minus,minus,p!=m and m!=minus,p==m)
    return result


def ring(g,name,length):
    def node(t):
        return f'{name}.{t%length}'
    for j in range(length):
        g[node(j)] = [node(j-1),node(j+1)]
    return node(-1),node(0)


def source(span=SPAN):
    # At the carry stage u AND (v XOR mode) = (u AND v) XOR (u AND mode).
    # Two local mode rings are switched by one travelling marker before step 19.
    gates = fib.gates()
    gates.insert(4,(fib.LANES+1,gates[3][1]))
    g,edges,_ = sweep_network(2,fib.HEADS,fib.LANES+2,[(0,())]*4+gates)
    marker = ring(g,'change',span)
    for i in (0,1):
        def node(lane,t):
            if lane=='marker':
                return f'change.{HALF*TICK+t}'
            return f'{i}:{lane}.{t}'
        splice(g,node,f'change{i}.',1+6*i,'marker',(fib.LANES,fib.LANES+1),write=False)
    return g,edges,marker


def rail(prefix,i,t,span=SPAN):
    period = span if (prefix,i) in (('',0),('try.',0),('thirdTry.',0)) else TICK
    return f'{prefix}out{i}.1.{t%period}'


class Inheritance:
    steps = STEPS
    reg = REG

    def __init__(self):
        self.span = self.steps*TICK
        g,self.edges,self.change = source(self.span)
        self.banks = [fib_reader.sample_bank(g,self.steps,TICK,k,prefix) for k,prefix in
                      ((1,'high.'),(0,'low.'))]
        self.slots = self.banks[0][0]+self.banks[1][0][:HALF]
        self.readers,plan,law = first.first_observer(g,self.banks,TICK,self.span,TICK)
        self.outputs = plan+law

        def install(prefix,book,begin,tap,long=()):
            pulse,rails = fib_reader.decoder_tree(g,book,TICK,self.span,begin,tap,
                                                  namespace=prefix,long_outputs=long)
            self.readers.append(pulse)
            self.outputs.extend(rails)

        def copy(d,t):
            return rail('law.',d,t) if d<2 else rail('',(3,5)[d-2],t)

        install('mail.',{word(*v):word(*v) for v in product(range(2),repeat=4)},
                (HALF-1)*TICK+180,copy)
        self.damage = []
        for i in (0,1):
            self.damage.append(ring(g,f'bad{i}',self.span))
            def node(lane,t):
                if lane=='marker':
                    return f'bad{i}.{(HALF-1)*TICK+t}'
                return f'mail.out{i}.{lane}.{t}'
            splice(g,node,f'damage{i}.',290,'marker',(0,1),write=False)

        def fresh(d,t):
            if d<2:
                return rail('mail.',2+d,t)
            return self.banks[0][2](1,t-(HALF+d-2)*TICK)

        install('new.',fresh_book(),(PLAN-1)*TICK+170,fresh)
        self.audit = ring(g,'audit',TICK)

        def trigger(d,t):
            if d==0:
                return rail('new.',0,t)
            return rail('mail.',d-1,t) if d<3 else f'audit.{t%TICK}'

        install('try.',trigger_book(),(PLAN-1)*TICK+350,trigger,(0,))
        for step,phase in ((PLAN,13),(PLAN+6,19)):
            def actuator(lane,t):
                if lane=='probe':
                    return rail('try.',0,step*TICK+t,self.span)
                return f'0:{lane}.{t}'
            splice(g,actuator,f'poke{step}.',phase,'probe',(fib.A,fib.A+1),write=True)

        def judge(d,t):
            if d<4:
                return rail('new.',d,t)
            if d==4:
                return rail('try.',0,t,self.span)
            if d<7:
                return rail('mail.',d-5,t)
            return self.banks[0][2](1,t-(PLAN+1+d-7)*TICK)

        install('end.',conclusion_book(),(ANSWER-1)*TICK+40,judge)
        self.extend(g,install)
        self.graph = g
        self.forward = branch.turn_table(g)

    def extend(self,g,install):
        """Subclasses can wire additional observers before the port table is built."""

    def start(self,a,b,minus,change,audit,damage=None,fault=None):
        if any(type(x) is not int or not 0<=x<4 for x in (a,b)):
            raise ValueError('Числа должны быть от 0 до 3.')
        if any(type(x) is not bool for x in (minus,change,audit)):
            raise ValueError('Проверьте параметры опыта.')
        if damage is not None and (type(damage) is not int or damage not in (0,1)):
            raise ValueError('Выберите один из двух разрядов сообщения.')
        if fault is not None and (type(fault) is not int or not 0<=fault<len(self.slots)):
            raise ValueError('Проверьте позицию ошибки.')
        q = self.readers+[p[0] for p in self.outputs+self.slots]
        q.extend(fib.encode(self.edges,a,b))
        q.extend(row[fib.LANES+int(minus)] for row in self.edges)
        if change:
            q.append(self.change)
        if audit:
            q.append(self.audit)
        if damage is not None:
            q.append(self.damage[damage])
        if fault is not None:
            k,i = divmod(fault,self.steps)
            q.append(self.banks[k][1][i])
        return q

    def tape(self,q,with_mode=False):
        i = len(self.readers)+len(self.outputs)+len(self.slots)
        return q[i:i+(7 if with_mode else 5)]

    def pair(self,q):
        return first.Researcher.pair(self,q)

    def state(self,q,step):
        pos = step*TICK
        words = []
        j = len(self.readers)
        for ns,n in self.reg:
            bits = []
            for i in range(n):
                u,v = rail(ns,i,pos-1,self.span),rail(ns,i,pos,self.span)
                if q[j]==(u,v):
                    bits.append('1')
                elif q[j]==(u.replace('.1.','.0.'),v.replace('.1.','.0.')):
                    bits.append('0')
                else:
                    raise ValueError(('Invalid output phase',step,i,q[j]))
                j += 1
            words.append(''.join(bits))
        return words

    def read(self,q):
        if q[:len(self.readers)]!=self.readers:
            raise ValueError('Unfinished run')
        at = len(self.readers)+len(self.outputs)
        return ''.join(str(p.index(edge)) for p,edge in zip(self.slots,q[at:]))


@lru_cache(maxsize=1)
def model():
    machine = Inheritance()
    machine.nodes = len(machine.graph)
    del machine.graph  # The web player only needs the forward table.
    return machine


_build = Lock()


def advance(table,q):
    """One tape transition, using occupancy counts for the long queue."""
    counts = {}
    for _,v in q:
        counts[v] = counts.get(v,0)+1
    for _ in range(TICK):
        for i,edge in enumerate(q):
            v = edge[1]
            count = counts.pop(v)-1
            if count:
                counts[v] = count
            q[i] = table[edge][count>0]
            w = q[i][1]
            counts[w] = counts.get(w,0)+1


def experiment(a,b,minus,change,audit,damage=None,fault=None):
    with _build:
        machine = model()
    q = machine.start(a,b,minus,change,audit,damage,fault)
    frames = []
    for step in range(STEPS+1):
        if step:
            advance(machine.forward,q)
        plan,old,mail,new,retry,final = machine.state(q,step)
        frames.append(dict(tape=machine.pair(q),first=plan[0]=='1',old=old,mail=mail,
                           blind=new[0]=='1',retry=retry=='1',answer=final[:2],
                           changed=final[2]=='1',invalid=final[3]=='1'))
    record = machine.read(q)
    return dict(frames=frames,high=record[:STEPS],low=record[STEPS:],fault=fault,
                minus=minus,change=change,audit=audit,damage=damage,
                nodes=machine.nodes,tick=TICK,pulses=len(q))
