"""An internal two-law experimenter on a two-bit reversible tape (R199–203)."""
from functools import lru_cache
from itertools import combinations, product

from experiments.paths import TRIALS
from experiments.logic import branch
from experiments.logic import fibonacci as fib
from experiments.logic import fib_reader
from experiments.logic.tape_rules import splice, sweep_network
from experiments.observers import witness

DATA = TRIALS / 'researcher_trials.json'
WATCH, STEPS = 10, 18
TICK = 4*(fib.STRIDE+16)
SPAN = STEPS*TICK
STARTS = tuple(product(range(4), range(4), (False, True)))


def histories(size):
    """Both columns of B; equal words leave a set of admissible laws."""
    words = {}
    for a,b,minus in STARTS:
        word = ''.join(witness.signals(2, a, b, size, minus))
        words.setdefault(word, []).append((a,b,minus))
    return words


def distance(size, target='decision'):
    """0 and 1 denote an identifiable law, 2 requires intervention."""
    rows = [(word, (a,b,2 if (a|b)&1 == 0 else int(r)))
            for word, starts in histories(size).items() for a,b,r in starts]
    def label(row):
        if target == 'probe':
            return row[2] == 2
        if target == 'pair':
            return row[:2]
        if target == 'decision':
            return row[2]
        raise ValueError('Unknown classification')
    return min((sum(i != j for i,j in zip(u,v)), x,y)
               for (u,x),(v,y) in combinations(rows,2) if label(x) != label(y))


def decisions():
    leaves = {}
    for word, starts in histories(WATCH).items():
        (a,b), = {(x,y) for x,y,_ in starts}
        laws = {r for _,_,r in starts}
        # Output rails: intervene, passive minus, A1 A0 B1 B0.
        value = f'{int(len(laws)>1)}{int(laws=={True})}{a:02b}{b:02b}'
        for j in range(-1,len(word)):
            received = word if j < 0 else word[:j]+str(1-int(word[j]))+word[j+1:]
            if leaves.setdefault(received,value) != value:
                raise ValueError('Ambiguous passive word')
    return leaves


def verdicts():
    """Inputs: intervene, passive minus, A1, B1 and three fresh high bits."""
    table = {}
    for flags in product(range(2),repeat=7):
        active,minus,x,y,*received = flags
        if active:
            # At transitions 11,12,13 the unperturbed high bits are x,y,x XOR y.
            # The probe adds the high-bit pattern 001 (plus) or 110 (minus).
            plus = (x,y,x^y^1)
            minus = sum(u != v for u,v in zip(received,plus)) >= 2
        table[''.join(map(str,flags))] = '01' if minus else '10'
    return table


def source(minus):
    gates = fib.gates()
    if minus:
        gates[3] = (fib.B, gates[3][1])
    return sweep_network(2, fib.HEADS, fib.LANES, [(0,()), (0,()), *gates])[:2]


def first_observer(g,banks,tick,span,period):
    """Use a full-window ring for the actuator. Other outputs may circulate faster."""
    def sample(bank,i,t):
        return banks[bank][2](1,t-i*tick)

    def watch(depth,t):
        return sample(*divmod(depth,WATCH),t)

    choose,plan = fib_reader.decoder_tree(
        g,decisions(),period,span,(WATCH-1)*tick+24,watch,long_outputs=(0,))

    for step,phase in ((WATCH,1),(WATCH+6,7)):
        def node(lane,t):
            if lane == 'probe':
                return f'out0.1.{(step*tick+t)%span}'
            return f'0:{lane}.{t}'
        splice(g,node,f'poke{step}.',phase,'probe',(fib.A,fib.A+1),write=True)

    def judge(depth,t):
        if depth < 4:
            i = (0,1,2,4)[depth]
            return f'out{i}.1.{t%(span if i==0 else period)}'
        return sample(0,WATCH+1+depth-4,t)

    decide,answer = fib_reader.decoder_tree(
        g,verdicts(),period,span,(WATCH+3)*tick+24,judge,namespace='law.')
    return [choose,decide], plan, answer


class Researcher:
    def __init__(self, minus):
        g, self.edges = source(minus)
        self.banks = [fib_reader.sample_bank(g,STEPS,TICK,k,prefix) for k,prefix in
                      ((1,'high.'),(0,'low.'))]
        self.slots = self.banks[0][0]+self.banks[1][0]

        self.readers,self.plan,self.answer = first_observer(g,self.banks,TICK,SPAN,SPAN)
        self.graph = g
        self.forward = branch.turn_table(g)

    def start(self,a,b,fault=None):
        if any(type(x) is not int or not 0 <= x < 4 for x in (a,b)):
            raise ValueError('Числа должны быть от 0 до 3.')
        if fault is not None and (type(fault) is not int or not 0 <= fault < 2*STEPS):
            raise ValueError('Проверьте номер повреждённого бита.')
        q = self.readers+[p[0] for p in self.plan+self.answer+self.slots]
        q.extend(fib.encode(self.edges,a,b))
        if fault is not None:
            k,i = divmod(fault,STEPS)
            q.append(self.banks[k][1][i])
        return q

    def tape(self,q):
        i = len(self.readers)+len(self.plan)+len(self.answer)+len(self.slots)
        return q[i:i+5]

    def pair(self,q):
        tape = self.tape(q)
        a,b = (sum((edge==self.edges[i][lane+1])<<i for i,edge in enumerate(tape[j::2]))
               for j,lane in ((1,fib.A),(2,fib.B)))
        if tape != fib.encode(self.edges,a,b):
            raise ValueError('Invalid tape phase')
        return a,b

    def registers(self,q,step):
        pos = step*TICK % SPAN
        def bit(i):
            name = ('out'+str(i) if i<6 else 'law.out'+str(i-6))+'.'
            edge = q[2+i]
            return [(name+str(k)+'.'+str((pos-1)%SPAN),name+str(k)+'.'+str(pos))
                    for k in (0,1)].index(edge)
        u,r,x,h,y,l,p,m = map(bit,range(8))
        law = {(0,0):None,(1,0):'plus',(0,1):'minus'}[p,m]
        return dict(active=bool(u),passive=bool(r),start=(2*x+h,2*y+l),law=law)

    def read(self,q):
        if q[:2] != self.readers:
            raise ValueError('Incomplete window')
        words = ''.join(str(p.index(edge)) for p,edge in zip(self.slots,q[10:]))
        return dict(**self.registers(q,STEPS), high=words[:STEPS], low=words[STEPS:])


@lru_cache(maxsize=2)
def model(minus):
    return Researcher(minus)


def experiment(a,b,minus,fault=None):
    if type(minus) is not bool:
        raise ValueError('Выберите один закон.')
    machine = model(minus)
    q = machine.start(a,b,fault)
    frames = []
    x,y = a,b
    for step in range(STEPS+1):
        if step:
            q = branch.run(machine.forward,q,TICK)[0]
            x,y = y, (y-x if minus else y+x)%4
        frames.append(dict(tape=machine.pair(q),reference=(x,y),**machine.registers(q,step)))
    return dict(frames=frames, **machine.read(q), fault=fault, minus=minus,
                nodes=len(machine.graph), pulses=len(q), tick=TICK)
