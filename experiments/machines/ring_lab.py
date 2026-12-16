"""R599–604. Interactive certificates for cyclic Boolean rules.

Read-once widths, a physical program, and the final one-bit output
are all computed separately. Programs are cached by rule, never by input.
"""
from functools import lru_cache
from itertools import combinations

from experiments.machines import boolean_program as logic
from experiments.machines import five_bits as bits
from experiments.machines import ring_width as rings
from experiments.machines import six_bits
from experiments.machines.five_frames import expand, template
from experiments.signals.read_bound import require

ORIENTED = tuple(c[0] for c in rings.classes(6))


def signature(mode):
    t = rings.example(6,mode)
    return ''.join(t[int(w,2)] for w in ORIENTED)


def table(n,rule):
    if n!=6:
        return rings.example(n)
    if type(rule) is not str or len(rule)!=14 or set(rule)-set('01'):
        raise ValueError('Нужно задать ответы на все 14 классов поворотов.')
    answers = {w:b for group,b in zip(rings.classes(6),rule) for w in group}
    return ''.join(answers[f'{i:06b}'] for i in range(64))


def branches(names,t):
    """A general width-seven program, no symmetry needed.

    Each prefix value gets an independent five-variable subprogram.
    Markers 5 and 6 protect the pending or finished answer while this
    branch is inactive. A successful branch is the only one computing
    with markers 0..4.
    """
    bits.verify(names,t)
    if len(names)<6:
        raise ValueError('Для разветвления требуется не меньше шести входов.')
    # Pick a split with the fewest hard five-input sections.
    def options():
        for prefix in combinations(names,len(names)-5):
            p = ''.join(prefix)
            rest = ''.join(c for c in names if c not in p)
            rows = bits.parts(bits.reorder(names,t,p+rest),2**len(p))
            cost = sum(5+(bits.optimum(rest,row)[0]>5) for row in rows)
            yield cost,p,rest,rows
    cost,p,rest,rows = min(options())
    script = []
    for address,row in enumerate(rows):
        code = format(address,f'0{len(p)}b')
        for j,(x,b) in enumerate(zip(p,code)):
            # An earlier true answer stays in 6. At the start of this
            # branch an earlier false or pending value (5) may enter 0.
            yes = '0000006' if j==0 else '0000056'
            no = '5555556'
            script.append(logic.Letter(x,*((yes,no) if b=='0' else (no,yes))))
        if bits.optimum(rest,row)[0]<=5:
            sub = bits.once(rest,row)
        else:
            sub = bits.repeat(rest,row)
        final = address+1==len(rows)
        for j,op in enumerate(sub):
            def guard(f):
                v = f[:5]+'56'
                if j==len(sub)-1:
                    if final:
                        return v[:5]+'01'
                    return v[:5].translate(str.maketrans('01','56'))+'56'
                return v
            script.append(logic.Letter(op.name,guard(op.zero),guard(op.one)))
    require(len(script)==cost+len(p)*len(rows))
    return tuple(script)


@lru_cache(maxsize=128)
def compiled(n,rule):
    t = table(n,rule)
    names = rings.NAMES[:n]
    width,order = bits.optimum(names,t)
    if n==5:
        program = bits.four(names,t)
        capacity = 4
    elif n==6:
        program = six_bits.program(t)
        capacity = 7
        require(len(program)==6+(width>7))
    else:
        program = branches(names,t)
        capacity = 7
    profile = bits.profile(names,t,order)
    levels = bits.check_program(names,t,program)
    literal = template(program,capacity)
    require(max(profile)==width and max(levels)<=capacity and len(literal)<=17400)
    remain = 2 if n<=6 else 3
    # In the row display the last inputs are in alphabetic order.
    endings = []
    for last in combinations(names,remain):
        suffix = ''.join(last)
        first = ''.join(x for x in names if x not in suffix)
        rows = bits.parts(bits.reorder(names,t,first+suffix),1<<len(first))
        endings.append(dict(first=first,last=suffix,rows=rows,count=len(set(rows))))
    return dict(n=n,order=order,width=width,profile=profile,levels=levels,
                program=''.join(op.name for op in program),capacity=capacity,
                cuts=endings,truth=t,mask=format(int(t[::-1],2),f'0{len(t)//4}x')),literal


def experiment(n=6,word='001011',rule=None):
    if type(n) is not int or not 5<=n<=8:
        raise ValueError('Выберите кольцо из 5–8 клеток.')
    if type(word) is not str or len(word)!=n or set(word)-set('01'):
        raise ValueError('Слово должно содержать по биту на клетку.')
    if rule is not None and type(rule) is not str:
        raise ValueError('Правило должно быть двоичной строкой.')
    rule = (signature('10') if rule is None else rule) if n==6 else ''
    base,literal = compiled(n,rule)
    t = base['truth']
    assignment = dict(zip(rings.NAMES,word))
    seed = expand(literal,assignment)
    group = rings.orbit(word)[0]
    twin = rings.orbit(word[::-1])[0]
    return dict(**base,word=word,rule=rule,orbits=ORIENTED,seed=seed,
                group=group,twin=twin,mirror=word[::-1],
                answer=int(t[int(word,2)]),reflection=int(t[int(word[::-1],2)]))
