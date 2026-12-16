"""R521, R529. Decode a spent phase program from occupancy alone.

A photograph is registered in the frame moving with the residue. It
does not include the escaping pulse. There is no need to know its color.
"""
from collections import Counter, defaultdict
from functools import lru_cache

from experiments.matter.formation import split
from experiments.matter.inverter import frames
from experiments.matter.m_counter import block
from experiments.matter.m_link import RULE
from experiments.machines.phase_machine import DELAY, WAIT, WIDTH, horizontal, library, phase, pulse
from experiments.signals.read_bound import require


def footprint(s):
    """For each temporal offset, one 180-cell view on a horizontal frame.

    At v=j the time since the reference diagonal is offset-j modulo six.
    Sample the right and left inputs of an actual pair at that instant.
    """
    images = [['0']*(2*WIDTH) for _ in range(6)]
    for t in range(6):
        y = 0
        for j,c in enumerate(s):
            sample = images[(t+j)%6]
            sample[2*j] = '1' if c!='0' else '0'
            sample[2*j+1] = '1' if y else '0'
            y = RULE[3*int(c)+y][0]
        require(not y)
        s,tail = block(s,'0')
        require(tail=='0')
    return tuple(map(''.join,images))


@lru_cache(maxsize=1)
def catalogue():
    photos = defaultdict(list)
    shapes = set()
    for f,tile in library().items():
        for i in range(6):
            w,y = block(tile.cells,pulse(i,DELAY+6))
            require(y==pulse(DELAY+int(f[i]),DELAY+6))
            groups,units = split(w)
            shapes.add((tuple(j for j,_ in groups),tuple(units)))
            for r,photo in enumerate(footprint(w)):
                photos[photo].append((f,i,r,int(f[i])))
    require(len(shapes)==225)
    for choices in photos.values():
        for k in (1,2,3):
            require(len({x[k] for x in choices})==len(choices))
        require(len({((i-r)%6,(o-r)%6) for _,i,r,o in choices})==1)
    return dict(photos)


def recover(photo, offset=None, incoming=None, outgoing=None):
    """All (program, initial phase, frame offset, final phase) explanations."""
    if type(photo) is not str or not photo or len(photo)%(2*WIDTH) or set(photo)-set('01'):
        raise ValueError('Нужны полные блоки по 180 отметок занятости.')
    for x in (offset,incoming,outgoing):
        if x is not None:
            phase(x)
    observed = [catalogue().get(photo[i:i+2*WIDTH],())
                for i in range(0,len(photo),2*WIDTH)]
    paths = [((f,),i,r,o) for f,i,r,o in observed[0]
             if (offset is None or offset==r) and (incoming is None or incoming==i)]
    for choices in observed[1:]:
        paths = [(p+(f,),first,r,o) for p,first,r,last in paths
                 for f,i,t,o in choices if r==t and last==i]
    return [p for p in paths if outgoing is None or p[3]==outgoing]


def take(program, initial, late=0):
    """Get the same occupancy from an ordinary raw horizontal history."""
    if type(late) is not int or late<0 or not program:
        raise ValueError('Нужна непустая программа и неотрицательное ожидание.')
    seed,_ = horizontal(program,initial)
    size = len(program)*WIDTH
    h = WAIT+(WIDTH+DELAY)*len(program)+6+late
    for row in frames(seed,h):
        pass
    photo = ''.join('1' if h-2*v+j in row else '0'
                    for v in range(1-size,1) for j in (0,1))
    return photo,(h-1)%6


if __name__ == '__main__':
    print(Counter(map(len,catalogue().values())))
    image,r = take(('012345','012345'),0)
    print(recover(image),recover(image,offset=r))
