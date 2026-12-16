"""R278–279. An integer certificate of strict loss of runs across a restored M."""
from functools import lru_cache
from itertools import product

from experiments.paths import CERTIFICATES
from experiments.matter import inverter
from experiments.matter.m_link import RULE

ZERO = '000000'


def runs(bits):
    return ('0'+bits).count('01')


def weights():
    """Lexicographic ternary 7-tuples. Entries starting with zero are implicit."""
    digits = ''.join((CERTIFICATES / 'run_weights.txt').read_text('ascii').split())
    if len(digits)!=2*3**6 or set(digits)-set('01234'):
        raise ValueError('Malformed window weights')
    return (0,)*3**6 + tuple(int(d)-1 for d in digits)


def column(state, inputs):
    """Update a single fixed v through successive values of u."""
    outputs = []
    for bit in inputs:
        out,state = RULE[3*state+int(bit)]
        outputs.append(str(out))
    return state,''.join(outputs)


def build_potential(weight):
    # Constraints H(new) >= H(old) + E(output) - E(input).
    edges = []
    for initial in range(3):
        for letters in product('012',repeat=7):
            x = ''.join(letters)
            before,_ = column(initial,x[:6])
            after,y = column(initial,x)
            old = (x[:6],y[:6],before)
            new = (x[1:],y[1:],after)
            edges.append((old,new,weight[int(y,3)]-weight[int(x,3)]))
    h = {old:0 for old,_,_ in edges}
    for _ in range(len(h)):
        changed = False
        for old,new,delta in edges:
            if h[new]<h[old]+delta:
                h[new] = h[old]+delta
                changed = True
        if not changed:
            break
    if any(h[new]-h[old]<delta for old,new,delta in edges):
        raise ArithmeticError('Invalid local inequality')
    base = h[ZERO,ZERO,0]
    return {key:value-base for key,value in h.items()},len(edges)


def verify(weight=None):
    """Verify all packet lengths. No numerical optimizer or sampling required."""
    weight = weights() if weight is None else weight
    for letters in product('01',repeat=7):
        x = ''.join(letters)
        if weight[int(x,3)]!=int(x.startswith('10')):
            raise ArithmeticError('Wrong binary boundary cost')
    h,edge_count = build_potential(weight)
    if any(h[x,x,0] for x in map(''.join,product('01',repeat=6))):
        raise ArithmeticError('Empty columns must contribute zero')

    @lru_cache(None)
    def cut(word,history):
        # The word is the configuration BEFORE the six input symbols.
        # Each sweep can grow it by at most one position.
        total = 0
        for c in word+'0'*7:
            state,out = column(int(c),history)
            total += h[history,out,state]
            history = out
        if '2' in history:
            raise ArithmeticError('Not past the output boundary')
        return total,history

    roots = {(phase,ZERO) for phase in inverter.CYCLE}
    if any(cut(*w)!=(-1,ZERO) for w in roots):
        raise ArithmeticError('Free M must have a common boundary potential')
    if cut('',ZERO)!=(0,ZERO):
        raise ArithmeticError('Invalid vacuum')
    queue = list(roots)
    seen = set(roots)
    neutral = 0
    for word,past in queue:
        left,y = cut(word,past)
        shifted,_ = inverter.sweep(word,int(past[0]))
        shifted = shifted.lstrip('0')
        for b in '01':
            x = past+b
            target = (shifted,x[1:])
            right,z = cut(*target)
            if y[1:]!=z[:5]:
                raise ArithmeticError('History mismatch')
            loss = weight[int(x,3)]-weight[int(y+z[-1],3)]+right-left
            if loss<0:
                raise ArithmeticError('Negative loss')
            if loss:
                continue
            neutral += 1
            if not shifted or (target in roots and ((word,past) not in roots or b=='1')):
                raise ArithmeticError('Neutral escape or return')
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return dict(columns=edge_count,contexts=len(h),states=len(seen),neutral=neutral,
                strict=2*len(seen)-neutral,width=max(len(word) for word,_ in seen))


def experiment(bits='10010000001', phase='2121'):
    """An illustrative finite trace, separate from the universal certificate."""
    if (not isinstance(bits,str) or not 1<=len(bits)<=32 or set(bits)-set('01')
            or phase not in inverter.CYCLE):
        raise ValueError('Укажите от 1 до 32 нулей и единиц и одну из шести фаз M.')
    word = phase
    out = []
    status = 'timeout'
    seen = {}
    for i in range(len(bits)+256):
        if i>=len(bits):
            if not word:
                status = 'lost'
                break
            if word.lstrip('0') in inverter.CYCLE:
                status = 'restored'
                break
            if word in seen:
                status = 'active' if '1' in out[seen[word]:] else 'other'
                break
            seen[word] = i
        word,b = inverter.sweep(word,int(bits[i]) if i<len(bits) else 0)
        out.append(str(b))
    result = ''.join(out)
    return dict(bits=bits,output=result,status=status,residue=word,
                before=runs(bits),after=runs(result))


if __name__=='__main__':
    print(verify())
    for bits,phase in [('10010000001','2121'),('10001','2121'),('111','2')]:
        print(experiment(bits,phase))
