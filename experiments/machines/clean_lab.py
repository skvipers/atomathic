"""Input validation and literal raw rows for the clean-program laboratory.

The browser checks the row a second way, with horizontal pairs on every
half-tick. Here the local certificates also check the seven alternative
input states, including all of their offsets.
"""
from functools import lru_cache

from experiments.machines import boolean_program as logic
from experiments.machines import clean_machine as cm
from experiments.machines import clean_readout as meter
from experiments.machines import compact_machine as compact
from experiments.machines import five_bits
from experiments.machines import gap_machine as gap
from experiments.machines import small_machine as small
from experiments.machines import spatial_machine as spatial
from experiments.machines.eraser import fire
from experiments.signals.read_bound import require

READERS = {
    'fast':meter.CLEAR[6], 'four':meter.CLEAR[4], 'three':meter.CLEAR[3],
    'adaptive':meter.ADAPT[True], 'quiet':meter.QUIET[3],
}


@lru_cache(maxsize=2048)
def local(f, cells, k, clearance):
    table = [cm.identity(i,cells,k,clearance) for i in range(len(f))]
    require(f==''.join(str(i) for i,j in table))
    return table


def _formula(mode, formula, mask, bits, compiler, capacity):
    if type(bits) is not str or len(bits)!=5 or set(bits)-set('01'):
        raise ValueError('Задайте пять двоичных входов.')
    if compiler not in ('short','barrington'):
        raise ValueError('Выберите способ компиляции.')
    if mode=='five':
        if type(capacity) is not int or capacity not in (4,5,7):
            raise ValueError('Выберите 4, 5 или 7 состояний.')
        names,t = 'ABCDE',five_bits.from_hex(mask)
    else:
        if type(formula) is not str or len(formula)>48 or set(formula)-set('ABCDE()!&|^ '):
            raise ValueError('Формула может содержать A–E, скобки и операции ! & | ^.')
        tree = logic.parse(formula)
        names,t = logic.truth_table(tree)
    once,order = five_bits.optimum(names,t)
    if mode=='formula' and compiler=='barrington':
        if formula.count('^')>3 or logic.dimensions(logic.binary_tree(tree))[1]>12:
            raise ValueError('В этом окне можно показать до 12 команд. Выберите короткую запись.')
        program = logic.compile_tree(tree)
    elif mode=='five' and once>capacity:
        program = (five_bits.four if capacity==4 else five_bits.repeat)(names,t)
    else:
        program = five_bits.short(names,t)
    widths = five_bits.check_program(names,t,program)
    assignment = dict(zip('ABCDE',bits))
    actions = logic.instructions(program,assignment)
    address = int(''.join(assignment[x] for x in names),2)
    if mode=='five':
        require(max(widths)<=capacity)
        if mask.lower()==five_bits.RING:
            require(five_bits.ring(bits)==int(t[address]))
    return actions,dict(names=names,truth=t,address=address,widths=widths,once=once,
                        best=order,order=''.join(s.name for s in program),
                        selected=[assignment[s.name] for s in program])


def experiment(mode='gaps', holes='0021202', goal='3444446', scheme='gaps',
               formula='(A & B) | !C', mask=five_bits.RING, bits='10101',
               compiler='short', initial=0, reader='fast', capacity=7):
    if mode not in ('gaps','table','formula','five'):
        raise ValueError('Выберите опыт.')
    cm.index(initial)
    if type(reader) is not str or reader not in READERS:
        raise ValueError('Выберите способ чтения.')
    info = {}
    literal = mode in ('formula','five')
    if literal:
        initial = 0
        scheme = 'compact'
        commands,info = _formula(mode,formula,mask,bits,compiler,capacity)
        if mode=='five' and capacity<7:
            scheme = 'small'
    elif mode=='table':
        commands = [cm.validate(goal)]
    else:
        if not 1<=len(gap.word(holes))<=25:
            raise ValueError('Введите от 1 до 25 позиций.')
        commands = [gap.table(holes)]
        scheme = 'gaps'

    if scheme=='gaps':
        if mode!='gaps':
            holes = gap.route(goal)
        stages = list(gap.emit(holes))
        per,pad,clearance = len(holes),gap.PITCH,7
    elif scheme=='small' and mode=='five':
        stages = list(small.emit(capacity,commands))
        holes = ''
        per = 1
        pad,clearance = small.shape(capacity)[3:]
    elif scheme=='compact':
        stages = list(compact.emit(commands))
        holes = ''
        per,pad,clearance = 2,compact.PITCH,14
    elif scheme in ('S','T') and mode=='table':
        stages = list(spatial.emit(commands,scheme))
        holes = ''
        per,pad,clearance = spatial.PER,spatial.PAD,11
    else:
        raise ValueError('Неизвестный способ записи.')

    u = 0
    start = pad
    mapping = cm.ID
    steps = []
    for j,(f,w,seed,h) in enumerate(stages):
        physical = local(f,w,h,clearance)
        state,off = physical[int(mapping[initial])]
        mapping = cm.compose(mapping,f.ljust(7,'0'))
        u += len(h)
        # Leading occupied cell on the actual horizontal frame at
        # (u,v) = (epoch+u, 1-epoch+start+off).
        steps.append(dict(table=f,state=state,offset=off,control=h,cells=w,
                          h=1+u+start+off,u=u,macro=(j+1)%per==0))
        start += len(w)

    target = cm.ID
    for cmd in commands:
        target = cm.compose(target,cmd)
    require(mapping==target if scheme!='small' else mapping[:capacity]==target[:capacity])
    result = int(mapping[initial])
    if literal:
        require(str(result)==info['truth'][info['address']])
        query = cm.BIT
        replies = [dict(output=fire(cm.STATES[i],query)[1],taps=[1],code=str(i))
                   for i in (0,1)]
        require(replies[0]['output']=='00' and replies[1]['output']=='01')
    else:
        query,taps = READERS[reader]
        replies = []
        for i in range(7):
            s,out,positions,code = meter.contacts(query,taps,i)
            require(not s)
            replies.append(dict(output=out,taps=positions,code=code))
    memory = ''.join(x[2] for x in reversed(stages))+cm.starter(initial,pad)
    control = ''.join(x[3] for x in stages)+query
    seed = memory+''.join('0'+b for b in control)
    require(len(seed)<=3000)
    return dict(mode=mode,scheme=scheme,holes=holes,commands=commands,initial=initial,
                labels=capacity if scheme=='small' else 7,
                seed=seed,epoch=len(memory)//2,per=per,steps=steps,table=mapping,
                answer=result,query=query,replies=replies,reader=reader,**info)
