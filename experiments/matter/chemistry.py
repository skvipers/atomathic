"""Finite travellers and their collisions on open binary and ternary tapes."""
from collections import Counter
from itertools import product
import json

from experiments.paths import DATA_DIR
from experiments.models import worlds

CATALOG = DATA_DIR / 'chemistry_catalog.json'
LIMIT = 8
PAD = 2*LIMIT+2
SIZE = 2*PAD+LIMIT+2


def offset(x):
    return ((x & -x).bit_length()-1) & ~1


def shape(x):
    return x >> offset(x) if x else 0


def text(x):
    return worlds.decode(x,x.bit_length()) if x else ''


def shift(x,d):
    return x << d if d>=0 else x >> -d


def separable(phases,even,odd,dx):
    """Can two nonempty disjoint components travel independently, half-step by half-step?"""
    start = phases[0]
    part = (start-1)&start
    while part and part>(start^part):
        left,right = part,start^part
        for i,expected in enumerate(phases[1:]):
            f = odd if i%2 else even
            left,right = f(left),f(right)
            if left&right or left|right!=expected:
                break
        else:
            if left==shift(part,dx) and right==shift(start^part,dx):
                return True
        part = (part-1)&start
    return False


def inventory(code):
    a,b = code.split('-')
    even,odd = worlds.layer(a,SIZE,0),worlds.layer(b,SIZE,1)
    result = {}
    counts = Counter()
    for word in range(1,1<<LIMIT,2):
        for parity in (0,1):
            seed = word<<parity
            x = seed<<PAD
            phases = [x]
            for t in range(1,LIMIT+1):
                y = even(x)
                x = odd(y)
                if not x:
                    break
                phases.extend((y,x))
                if shape(x)==seed:
                    counts['returns']+=1
                    dx = offset(x)-PAD
                    cycle = [shape(z) for z in phases[:-1:2]]
                    key = min(cycle)
                    if key not in result:
                        i = cycle.index(key)
                        result[key] = dict(dx=dx,phases=cycle[i:]+cycle[:i],
                                           split=separable(phases,even,odd,dx))
                    break
    return list(result.values()),counts['returns']


def scan():
    stats = Counter()
    catalog = {}
    for a,b in product(worlds.MAPS,repeat=2):
        code = a+'-'+b
        cycles,returns = inventory(code)
        stats['returns'] += returns
        stats['cycles'] += len(cycles)
        particles = sorted((p for p in cycles if not p['split']),key=lambda p:p['phases'][0])
        if not particles:
            continue
        catalog[code] = [[p['dx'],*p['phases']] for p in particles]
        moving = [p for p in particles if p['dx']]
        stats['particles'] += len(particles)
        stats['moving'] += len(moving)
        stats['moving_worlds'] += bool(moving)
        stats['two_speeds'] += len({p['dx']/len(p['phases']) for p in particles})>=2
        stats['both_directions'] += any(p['dx']>0 for p in moving) and any(p['dx']<0 for p in moving)
        stats['complex_moving'] += sum(min(x.bit_count() for x in p['phases'])>1 for p in moving)
    return dict(stats=dict(stats),catalog=catalog)



MOLECULE = '31128803'


def pairs(digits,base=3):
    return tuple(bytes(divmod(int(i),base)) for i in '0'+digits)


def apply_pairs(rule,row):
    base = 3 if len(rule)==9 else 2
    return b''.join(rule[base*a+b] for a,b in zip(row[::2],row[1::2]))


def aligned_step(rule,row):
    """Keep entire active pairs. Return displacement of the new pair origin."""
    y = b'\0'+apply_pairs(rule,row)+b'\0'
    left = (len(y)-len(y.lstrip(b'\0')))&~1
    end = len(y.rstrip(b'\0'))
    return y[left:end+end%2],left-1


def trajectory(code,seed,steps):
    """Fixed coordinates with at least one unused cell beyond each light cone."""
    base = 2 if len(code)==7 else 3
    rules = [pairs(part,base) for part in code.split('-')]
    margin = steps+2+steps%2
    row = bytes(margin)+bytes(map(int,seed))+bytes(len(seed)%2+margin)
    yield row
    for h in range(steps):
        if h%2:
            row = b'\0'+apply_pairs(rules[1],row[1:-1])+b'\0'
        else:
            row = apply_pairs(rules[0],row)
        yield row


def independent(digits,loop,dx):
    """Test every disjoint bipartition including interlaced components."""
    sites = [i for i,v in enumerate(loop[0]) if v]
    code = digits+'-'+digits
    seed = ''.join(map(str,loop[0]))
    period = len(loop)
    whole = list(trajectory(code,seed,period))
    for mask in range(1,1<<(len(sites)-1)):
        a,b = list(seed),list(seed)
        for k,i in enumerate(sites):
            (a if mask>>k&1 else b)[i]='0'
        for t,(left,right) in enumerate(zip(trajectory(code,a,period),trajectory(code,b,period))):
            if any((u and v) or u+v!=w for u,v,w in zip(left,right,whole[t])):
                break
            if t==0:
                x,y = left,right
        else:
            if left==translate(x,dx) and right==translate(y,dx):
                return True
    return False


def translate(row,d):
    if d>0:
        return bytes(d)+row[:-d]
    if d<0:
        return row[-d:]+bytes(-d)
    return row


def molecule_cycle(digits):
    rule = pairs(digits)
    x = bytes([1,1])
    seen = {}
    d = 0
    for h in range(25):
        if not x or len(x)>12:
            return
        if x in seen:
            first,pos = seen[x]
            loop = list(seen)[first:]
            if min(len(z)-z.count(0) for z in loop)>=2 and any(2 in z for z in loop):
                return first,d-pos,loop
            return
        seen[x]=h,d
        x,dx=aligned_step(rule,x)
        d+=dx


def ternary_scan():
    periods = Counter()
    candidates = 0
    longest = []
    for a,b,c,d,e in product('012345678',repeat=5):
        digits = f'3{a}12{b}{c}{d}{e}'
        cycle = molecule_cycle(digits)
        if cycle:
            first,dx,loop = cycle
            candidates+=1
            if independent(digits,loop,dx):
                continue
            if not periods or len(loop)>max(periods):
                longest.clear()
            periods[len(loop)]+=1
            if len(loop)==max(periods):
                longest.append(digits)
    return dict(candidates=candidates,periods=dict(periods),longest=longest)


def meetings(catalog):
    for code,particles in catalog.items():
        for right,left in product(particles,repeat=2):
            if right[0]>0>left[0]:
                # All opposing pairs in this catalogue have period one.
                assert right[0]==2 and left[0]==-2
                yield code,right[1],left[1]


def binary_collision(code,a,b,gap,ticks=16):
    x,y = b<<gap,a
    def run(bits):
        return list(worlds.line(code,text(bits),ticks))[-1]
    result = run(x|y)
    left,right = run(x),run(y)
    if not result:
        return 'empty'
    if result==left|right:
        return 'pass'
    if shape(result)==a:
        return 'right'
    if shape(result)==b:
        return 'left'
    return 'other'


def collisions(catalog):
    results = Counter()
    changed = 0
    for code,a,b in meetings(catalog):
        outcomes = [binary_collision(code,a,b,g) for g in (12,14)]
        results.update(outcomes)
        changed+=outcomes[0]!=outcomes[1]
    return dict(outcomes=dict(results),changed=changed)

def classify(row):
    """Match the entire aligned row to a free cycle, optionally with a right mover."""
    if not any(row):
        return 'empty'
    left = (len(row)-len(row.lstrip(b'\0')))&~1
    word = row[left:].rstrip(b'\0')
    if word==bytes([1]):
        return 'right'
    for phase in molecule_cycle(MOLECULE)[2]:
        if word==phase.rstrip(b'\0'):
            return 'molecule'
        if word==phase+bytes([1]):
            return 'both'
    raise ValueError('Неизвестный выход реакции.')


def reaction(n):
    # First contact after four half-steps at positions 4 and 5.
    seed = '1000000001'
    if n is not None:
        seed+='0'*(13+2*n)+'1'
    return seed


def experiment(pair=None,n=0,gap=12):
    if (n is not None and (type(n)!=int or not 0<=n<=17)
            or type(gap)!=int or gap not in (12,14,16,18)):
        raise ValueError('Проверьте расстояние между частицами.')
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))['catalog']
    choices = list(meetings(catalog))
    if pair is None:
        code = MOLECULE+'-'+MOLECULE
        seed = reaction(n)
        steps = 20 if n is None else 18+n
        rows = list(trajectory(code,seed,steps))
        # classify at an even half-step, when the first active pair starts at index zero
        outcome = classify(rows[steps-steps%2])
    else:
        if type(pair)!=int or not 0<=pair<len(choices):
            raise ValueError('Выберите встречную пару из каталога.')
        code,a,b = choices[pair]
        seed = text(a|b<<gap)
        steps = 24
        rows = list(trajectory(code,seed,steps))
        outcome = binary_collision(code,a,b,gap,steps//2)
    lo = min(len(r)-len(r.lstrip(b'\0')) for r in rows)
    hi = max(len(r.rstrip(b'\0')) for r in rows)
    return dict(code=code,seed=seed,rows=[''.join(map(str,r[lo:hi])) for r in rows],
                outcome=outcome,choices=[[k,text(a),text(b)] for k,a,b in choices])


if __name__=='__main__':
    data = scan()
    data['binary'] = collisions(data['catalog'])
    data['ternary'] = ternary_scan()
    CATALOG.write_text(json.dumps(data,separators=(',',':'))+'\n',encoding='utf-8')
    print(data['stats'],data['binary'],data['ternary'])
