"""R572, R588. Exchange a spatial vacancy with a binary control word.

Each of the three operations from gap_machine has two physical forms.
They leave precisely the same *position*, symbol, and phase at the
end of the operation. Switching representation requires no translator.
"""
from experiments.machines import compact_machine as compact
from experiments.machines import clean_machine as cm
from experiments.machines import gap_machine as gap
from experiments.machines.boolean_program import inverse
from experiments.matter.m_counter import block
from experiments.signals.read_bound import require

FINAL = '1523046'
PREFIX = ('4130256','4530266','4530216')
WIDTH = 3*compact.PITCH+34
DURATION = 3*compact.STEPS+len(gap.PULSE)


def layout(hole, mode):
    if hole not in ('0','1','2') or mode not in ('S','T'):
        raise ValueError('Операция 0, 1, 2 и её запись S или T.')
    i = int(hole)
    a = 0 if mode=='S' else i
    b = i if mode=='S' else 0
    prefix = compact.route(PREFIX[a])
    cells = compact.FRESH*2+gap.TILES[b].ljust(34,'0')+compact.FRESH
    seed = ''.join(c+'0' for c in reversed(cells))
    packet = ''.join(compact.library()[g] for g in prefix)+gap.PULSE+compact.library()[FINAL]
    return cells,seed,packet


def horizontal(holes, modes, initial=0, one_bit=False):
    if type(modes) is not str or len(gap.word(holes))!=len(modes):
        raise ValueError('Нужен способ записи для каждой операции.')
    parts = [layout(x,m) for x,m in zip(holes,modes)]
    memory = ''.join(s for _,s,h in reversed(parts))+cm.starter(initial)
    control = ''.join(h for w,s,h in parts)+(cm.BIT if one_bit else cm.READ)
    return memory+''.join('0'+b for b in control),len(memory)//2,len(control)


def certificate():
    cells = []
    histories = []
    offsets = {}
    for j,f in enumerate(gap.TABLES):
        # The same final permutation is used in all cases. Moving the
        # operation into the flow requires only a local change of prefix.
        require(PREFIX[j]==cm.compose(cm.compose(f,inverse(FINAL)),inverse(gap.TABLES[0])))
        require(cm.compose(cm.compose(PREFIX[0],f),FINAL)==f)
        for mode in 'ST':
            w,s,h = layout(str(j),mode)
            require((len(w),len(h),s.count('1'),h.count('1'))==(WIDTH,DURATION,25,59))
            if mode=='S':
                histories.append(h)
            else:
                cells.append(w)
            # Verify the full 121-step rectangle, including all interfaces.
            # A carrier at offset 0..13 in the previous 28-cell final tile
            # has at least 15 input columns. Additional blanks are transparent.
            for i in range(7):
                after,y = block(cm.STATES[i].ljust(15,'0')+w,h)
                require(not y.strip('0'))
                off = len(after)-len(after.lstrip('0'))-15-WIDTH+compact.PITCH
                result = int(f[i])
                require(0<=off<=13)
                expected = '0'*(15+WIDTH-compact.PITCH+off)+cm.STATES[result]
                require(after==expected.ljust(15+WIDTH,'0'))
                require(offsets.setdefault(result,off)==off)
    require(len(set(cells))==len(set(histories))==1)
    return tuple(offsets[i] for i in range(7))


if __name__ == '__main__':
    print(certificate())
