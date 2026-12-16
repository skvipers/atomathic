"""R502, R504, R507, R522–523. Pulse widths and exact echo thresholds.

The second half uses only finite prefixes of the tape and arbitrary quiet
waiting intervals. No arbitrary horizon is needed to certify a safe gap.
"""
from functools import lru_cache


from experiments.matter.m_counter import block
from experiments.machines.phase_machine import ID, ZERO, check_word, library, pulse
from experiments.machines.pulse_adder import X, Y, local
from experiments.signals.read_bound import require

RANK = {
    1: ('10111200020001102121121212202', (7,7,7,13,13,19)),
    2: ('101120001020000111221012020', (19,15,9,15,15,21)),
    3: ('101112000220201111202022020', (7,7,13,16,7,24)),
    4: ('10112000001111111111100000', (18,20,17,15,12,20)),
    5: ('101120000010101000100111001', (33,35,33,31,26,36)),
    6: ('10112000010010110010100111001', (35,37,39,38,34,42)),
}
ROTATE = (('',0), ('110101111001',13), ('11111001',8), ('10111001',9),
          ('111001111001',16), ('101001111001',17))


def witnesses():
    for k,(w,times) in RANK.items():
        check_word(w,times,120)
        require(len(set(t%6 for t in times))==k)
        if k==6:
            require(any((t-times[0]-i)%6 for i,t in enumerate(times)))
    for k,(w,t) in enumerate(ROTATE):
        require(t%6==k)
        check_word(w,range(t,t+6),120)
    return tuple(len(w) for w,_ in RANK.values()),tuple(len(w) for w,_ in ROTATE)


def immunity(words, phases, width, gap, extras):
    """Prove that up to 'extras' additional 1s leave the output unchanged.

    Set S contains all initial states just *before* a pulse. One closure
    gives all possible states just before the next pulse. Duplicates are
    merged only by exact equality of the whole retained prefix.
    """
    @lru_cache(None)
    def step(s,c):
        return block(s,c)

    S = {block(w[:width],'0'*i)[0] for w in words for i in phases}
    sizes = [len(S)]
    for _ in range(extras):
        next_states = set()
        for s in S:
            t = step(s,'1')[0]
            for _ in range(gap-1):
                t = step(t,'0')[0]
            while t not in next_states:
                next_states.add(t)
                t = step(t,'0')[0]
        S = next_states
        sizes.append(len(S))
        # Compare (0,0,...) and (1,0,...) from every reachable state.
        # Once the same pair is revisited all later outputs are covered.
        checked = set()
        for t in S:
            a,x = step(t,'0')
            b,y = step(t,'1')
            while True:
                require(x==y)
                if a==b or (a,b) in checked:
                    break
                checked.add((a,b))
                a,x = step(a,'0')
                b,y = step(b,'0')
    step.cache_clear()
    return tuple(sizes)


def times(w, hits, stop=144):
    """Absolute times with a certificate of silence after the last step."""
    require(hits and min(hits)>=0 and max(hits)<stop)
    h = ''.join('1' if j in hits else '0' for j in range(stop))
    t,y = block(w,h)
    require('2' not in y and block(t,ZERO)==(t,ZERO))
    return tuple(i for i,c in enumerate(y) if c=='1')


@lru_cache(maxsize=1)
def certificate():
    words = [w.cells for w in library().values()]
    pair = immunity(words,range(6),10,10,1)
    triple = immunity(words,range(6),42,17,2)
    digit = immunity([x+y for x in X for y in Y],range(2),14,7,1)
    for f,extra,wanted in (('000341',(9,),(74,)),('014542',(16,32),())):
        cells = library()[f].cells
        require(times(cells,(0,))==(78,))
        require(times(cells,(0,)+extra)==wanted)
    w = X[1]+Y[0]
    require(times(w,(0,))==(12,) and times(w,(0,6))==(12,13))
    # A quiet gap may be extended by any multiple of six, independently.
    for s,phases,expected in (
        (library()[ID].cells,(0,4,5,0),((78,),(),(),(23,24))),
        (w,(0,1,4),((12,),(),(5,))),
    ):
        for i,events in zip(phases,expected):
            require(times(s,(i,),180)==events)
            s = block(s,pulse(i,180))[0]
    # Silence at the far end is not a guarantee of intact memory.
    s = local(1,0,0)[0]
    require(s[8]=='1')
    for i in range(6):
        v,y = block(s,pulse(i,60))
        require(y=='0'*60 and block(v,ZERO)==(v,ZERO))
        require(v[8]==str(int(i>=2)))
    return pair,triple,digit


if __name__ == '__main__':
    print('Minimum width witnesses', witnesses())
    print('Reachable prefix sizes', certificate())
