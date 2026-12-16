"""R221, R224–226. Reversible learner with one probe per pair of claims."""
from itertools import product
import random

from experiments.paths import TRIALS
from experiments.logic import branch
from experiments.logic import fib_reader
from experiments.logic import fibonacci as fib
from experiments.observers import inheritance as h
from experiments.logic.tape_rules import splice

DATA = TRIALS / 'learning_trials.json'
ROUNDS = 13
TICK = h.TICK
ROUND = 8*TICK
SPAN = ROUNDS*ROUND
# 32 strides advance by 6 places modulo 13. Each round a fresh slot arrives.
SHORT = ROUNDS*h.STRIDE
POLICIES = ('learn','greedy','personal','relay')
# Slot 0 is the relay, slot 1 the independently checked claim.


def forced(i,explore):
    return i < 3 or (explore and (i-2)%4==0)


def choose_book():
    return {h.word(a,b,c,clock):str(int(clock or a+b+c>=2))
            for a,b,c,clock in product(range(2),repeat=4)}


def update_book():
    rows = {}
    for inputs in product(range(2),repeat=8):
        a,b,c,selected,r,v,read_r,read_v = inputs
        mismatch = (v^read_v) if selected else (r^read_r)
        memory = (b,c,mismatch) if selected else (a,b,c)
        rows[h.word(*inputs)] = h.word(*memory,mismatch,read_r if not selected else r,
                                        read_v if selected else v)
    return rows


def edge(prefix,t,period):
    return f'{prefix}.{(t-1)%period}',f'{prefix}.{t%period}'


class Learner:
    """Two independent copies of the old source, one shared decision pulse."""
    def __init__(self):
        g = {}
        self.sources = []
        for k in (0,1):
            graph,edges,_ = h.source(SPAN)
            prefix = f's{k}:'
            g.update({prefix+u:[prefix+v for v in row] for u,row in graph.items()})
            self.sources.append([[(prefix+u,prefix+v) for u,v in row] for row in edges])
            h.ring(g,f'claim{k}',SHORT)
            for v in (0,1):
                h.ring(g,f'read{k}.{v}',SPAN)

            def reader(lane,t):
                if lane=='source':
                    return f'{prefix}1:{fib.B+1}.{t}'
                return f'read{k}.{lane}.{2*TICK+t}'
            splice(g,reader,f'sample{k}.',6,'source',(0,1),write=False)

        h.ring(g,'clock',SHORT)

        def choice(d,t):
            if d==3:
                return f'clock.{t%SHORT}'
            return f'mem.out{d}.1.{(ROUND+t)%SHORT}'

        def update(d,t):
            if d<3:
                return f'mem.out{d}.1.{(ROUND+t)%SHORT}'
            if d==3:
                return f'pick.out0.1.{t}'
            if d<6:
                return f'claim{d-4}.{t%SHORT}'
            return f'read{d-6}.1.{t}'

        # Install the memory tree first because choose taps its output rails.
        # The pick rail is created afterwards, so both trees need pre-existing
        # taps. Build the pick tree against temporary names and attach them last.
        taps = {}
        def deferred(d,t):
            name = choice(d,t)
            if d==3:
                return name
            label = 'tap.'+name
            taps[label] = name
            g.setdefault(label,[])
            return label

        pick,_ = fib_reader.decoder_tree(g,choose_book(),SPAN,ROUND,60,deferred,
                                         namespace='pick.')
        learn,_ = fib_reader.decoder_tree(g,update_book(),SHORT,ROUND,2*TICK+60,
                                         update,namespace='mem.')
        for label,name in taps.items():
            neighbors = g.pop(label)
            g[name].extend(neighbors)
            for v in neighbors:
                g[v][g[v].index(label)] = name

        for k in (0,1):
            for step,phase in ((1,13),(7,19)):
                def actuator(lane,t):
                    if lane=='probe':
                        return f'pick.out0.{k}.{step*TICK+t}'
                    return f's{k}:0:{lane}.{t}'
                splice(g,actuator,f'poke{k}.{step}.',phase,'probe',(fib.A,fib.A+1),write=True)

        self.readers = [pick,learn]
        self.graph = g
        self.forward = branch.turn_table(g)

    def start(self,rows,explore=True):
        if len(rows)!=ROUNDS:
            raise ValueError('Expected thirteen rounds')
        q = self.readers.copy()
        q.extend(edge('pick.out0.0',-i*ROUND,SPAN) for i in range(ROUNDS))
        for j in range(6):
            q.extend(edge(f'mem.out{j}.0',-i*ROUND,SHORT) for i in range(ROUNDS))
        for k in (0,1):
            q.extend(edge(f'read{k}.0',-i*ROUND,SPAN) for i in range(ROUNDS))
        for source in self.sources:
            q.extend(fib.encode(source,0,0))
            q.extend(row[fib.LANES] for row in source)
        # Later pulses cannot be inspected by the learner except at explicit taps.
        for i,(claims,truth) in enumerate(rows):
            if forced(i,explore):
                q.append(edge('clock',-i*ROUND,SHORT))
            for k in (0,1):
                if claims[k]:
                    q.append(edge(f'claim{k}',-i*ROUND,SHORT))
                if truth[k] != (rows[i-1][1][k] if i else 0):
                    q.append(edge(f's{k}:change',h.HALF*TICK-i*ROUND,SPAN))
        return q

    def read(self,q):
        if q[:2]!=self.readers:
            raise ValueError('Incomplete run')
        out = []
        for i in range(ROUNDS):
            values = []
            for j,prefix in enumerate(['pick.out0',*(f'mem.out{k}' for k in range(6)),
                                       'read0','read1']):
                length = SHORT if 1<=j<=6 else SPAN
                options = [edge(prefix+'.'+str(k),-i*ROUND,length) for k in (0,1)]
                values.append(options.index(q[2+j*ROUNDS+i]))
            out.append(values)
        return out


def simulate(rows,policy):
    """External recurrence. The chosen law reading is the only feedback."""
    memory = []
    output = []
    for i,(claims,truth) in enumerate(rows):
        if policy in ('learn','greedy'):
            chosen = int(forced(i,policy=='learn') or sum(memory)>=2)
        else:
            chosen = int(policy=='personal')
        read = [0,0]
        read[chosen] = truth[chosen]
        changed = read[chosen]^claims[chosen]
        answers = list(claims)
        answers[chosen] = read[chosen]
        if chosen:
            memory = (memory+[changed])[-3:]
        output.append([chosen,*([0]*(3-len(memory))+memory),changed,*answers,*read])
    return output


def expected(rates,policy):
    """Expected cumulative mistakes for independent pairs, by exact state propagation."""
    distribution = {0:1.0}
    total = 0.
    history = []
    for i,p in enumerate(rates):
        following = {}
        for state,mass in distribution.items():
            if policy in ('learn','greedy'):
                personal = forced(i,policy=='learn') or state.bit_count()>=2
            else:
                personal = policy=='personal'
            total += mass*(0.5 if personal else p)
            if personal:
                for bit,chance in enumerate((1-p,p)):
                    k = (2*state+bit)%8
                    following[k] = following.get(k,0)+mass*chance
            else:
                following[state] = following.get(state,0)+mass
        distribution = following
        history.append(total)
    return history


def mean_until_lock(p):
    """Mean number of personal probes, including the three calibration rounds."""
    if not 0<=p<=1:
        raise ValueError('Probability outside [0,1]')
    if p==1:
        return float('inf')
    q = 1-p
    e11 = (1/q+1+p)/(1-p*p)
    e01 = 1+p*e11
    e10 = 1+p*e01
    return 3+p*p*e11+p*p*q*(e10+e01)


def sequence(rates,seed):
    rng = random.Random(seed)
    rows = []
    for p in rates:
        r,v = rng.randrange(2),rng.randrange(2)
        # A fair early switch makes the relay uninformative about the late rate.
        early = rng.randrange(2)
        late_r,late_v = int(rng.random()<p),int(rng.random()<p)
        rows.append(((r,v),(r^early^late_r,v^late_v)))
    return rows


def experiment(before=0,after=100,split=3,count=13,seed=1):
    if (any(type(x) is not int for x in (before,after,split,count,seed))
            or count not in (13,64,128,256) or not 0<=split<=count
            or not 0<=before<=100 or not 0<=after<=100 or not 0<=seed<=999999):
        raise ValueError('Проверьте длину серии, момент смены и вероятности.')
    rates = [before/100]*split+[after/100]*(count-split)
    rows = sequence(rates,seed)
    runs = {}
    for policy in POLICIES:
        trace = simulate(rows,policy)
        errors,total = [],0
        for (_,truth),out in zip(rows,trace):
            total += sum(x!=y for x,y in zip(truth,out[5:7]))
            errors.append(total)
        runs[policy] = dict(trace=trace,errors=errors,mean=expected(rates,policy))
    return dict(rows=rows,runs=runs,before=before,after=after,split=split,count=count,seed=seed)
