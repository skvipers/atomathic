"""Repeated reactions of M. Positions count cells, time counts half-steps."""
from itertools import combinations

from experiments.matter.chemistry import MOLECULE, trajectory

CODE = MOLECULE+'-'+MOLECULE
OFFSETS = {'0': (9,13), '1': (3,11)}
# First row with a settled product for a final group of 0..6 incoming units.
TAIL = (0,5,11,13,16,22,29)


def cells(seed,steps):
    """Sparse rows on the original coordinate axis, including negative positions."""
    margin = steps+2+steps%2
    for row in trajectory(CODE,seed,steps):
        yield {i-margin:v for i,v in enumerate(row) if v}


def starting_word(positions,with_m=True):
    word = ['0']*(max(positions)+1)
    if with_m:
        word[0]=word[9]='1'
    for x in positions:
        word[x]='1'
    return ''.join(word)


def molecule(edge):
    return {i:2 for i in range(edge-3,edge+1)}


def search():
    """Enumerate pairs in one 20-cell block. Retain the full restored M and
    either vacuum or one separated left mover, without any other debris."""
    found = {}
    for offsets in combinations(range(1,20,2),2):
        seed = starting_word([28+x for x in offsets])
        row = list(cells(seed,25))[-1]
        m = molecule(23)
        if any(row.get(x)!=2 for x in m):
            continue
        extra = tuple(x for x in row if x not in m)
        if len(extra)<=1 and all(x<19 and x%2==0 and row[x]==1 for x in extra):
            found[offsets] = extra
    return found


def setup(mode,bits,count):
    if mode=='bits':
        incoming = [28+20*i+x for i,b in enumerate(bits) for x in OFFSETS[b]]
        end = 14+11*len(bits)
        checkpoints = list(range(14,end+1,11))
        slots = [41+20*i-end for i in range(len(bits))]
    elif mode=='seven':
        incoming = [31+8*i for i in range(count)]
        q,r = divmod(count,7)
        end = 14+34*q+TAIL[r]
        checkpoints = list(range(14,end+1,34))
        slots = [41+56*i-end for i in range((count+5)//7)]
    else:
        incoming = [33+4*i for i in range(count)]
        end = 14+3*count
        checkpoints = list(range(14,end+1,3))
        slots = []
    return incoming,end,checkpoints,slots


def experiment(mode='bits',bits='1011',count=7,control=False):
    if (mode not in ('bits','seven','absorb') or type(control)!=bool
            or not isinstance(bits,str) or not 1<=len(bits)<=8 or set(bits)-set('01')
            or type(count)!=int or not 1<=count<=21):
        raise ValueError('Нужно от 1 до 8 бит или от 1 до 21 входящей единицы.')
    incoming,end,checkpoints,slots = setup(mode,bits,count)
    seed = starting_word(incoming,not control)
    rows = list(cells(seed,end))
    lo = min(min(r) for r in rows)
    hi = max(max(r) for r in rows)
    final = rows[-1].copy()
    outputs = []
    if control:
        slots,checkpoints = [],[]
    else:
        for x in slots:
            if final.get(x)==1:
                outputs.append(x-lo)
                del final[x]
    result = ''.join(str(rows[-1].get(x,0)) for x in slots)
    # Match the entire residue, including parity of the active pair.
    edge = min(final)+3
    if control and final=={x-end:1 for x in incoming}:
        outcome = 'free'
    elif (edge-end)%2==0 and final==molecule(edge):
        outcome = 'molecule'
    elif (edge-end)%2==0 and final==molecule(edge)|{edge+2:1}:
        outcome = 'both'
    elif len(final)==1 and final.get(edge-3)==1 and (edge-3-end)%2==0:
        outcome = 'right'
    else:
        raise ValueError('Остаток не совпадает с ожидаемыми свободными структурами.')
    return dict(code=CODE,seed=seed,inputs=len(incoming),outcome=outcome,outputs=outputs,
                result=result,checkpoints=checkpoints,slots=[x-lo for x in slots],
                rows=[''.join(str(row.get(i,0)) for i in range(lo,hi+1)) for row in rows])


if __name__=='__main__':
    print(search())
