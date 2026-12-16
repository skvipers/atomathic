"""R495, R497, R569, R586. A concrete Barrington compiler in Atomathic.

A letter has one input name and two permutations. Composition follows
physical traversal, left to right. The compiler does not see input values.
The terminal is 11 after an initial isolated unit, so only truth emits
a single pulse. See BOOLEAN_PROGRAM.md for scope and sources.
"""
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations, permutations, product

from experiments.machines import compact_machine as compact
from experiments.machines import gap_machine as gap
from experiments.machines import phase_machine as phase
from experiments.machines.clean_machine import ID, compose
from experiments.signals.read_bound import require

TARGET = '1234056'


@dataclass(frozen=True)
class Letter:
    name: str
    zero: str
    one: str

    def choose(self, assignment):
        value = assignment[self.name]
        if value not in (0,1,'0','1'):
            raise ValueError('Ожидается двоичное значение.')
        return self.one if int(value) else self.zero


def instructions(program, assignment):
    return [s.choose(assignment) for s in program]


def evaluate(program, assignment):
    result = ID
    for f in instructions(program,assignment):
        result = compose(result,f)
    return result


def launch(program, assignment, machine='compact'):
    """One raw row per assignment, each position literal or constant."""
    if machine=='gaps':
        w = ''.join(adapt(s).choose(assignment) for s in program)
        return gap.horizontal(w,0,True)[0]
    commands = instructions(program,assignment)
    if machine=='compact':
        return compact.horizontal(commands,0,True)[0]
    if machine=='phase':
        return phase.horizontal(phase.compile_program(f[:6] for f in commands),0)[0]
    raise ValueError('Неизвестный физический формат.')


def parse(text):
    """Single-letter variables. Usual precedence ! then & then ^ then |."""
    if not isinstance(text,str):
        raise ValueError('Нужна формула.')
    s = ''.join(text.split())
    p = 0

    def take(c):
        nonlocal p
        if p<len(s) and s[p]==c:
            p += 1
            return True
        return False

    def read(level):
        nonlocal p
        if level<3:
            op = '|^&'[level]
            left = read(level+1)
            while take(op):
                left = (op,left,read(level+1))
            return left
        if take('!'):
            return ('!',read(3))
        if take('('):
            result = read(0)
            if not take(')'):
                raise ValueError('Пропущена закрывающая скобка.')
            return result
        if p<len(s) and s[p] in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            p += 1
            return s[p-1]
        raise ValueError('Ожидается буква от A до Z или выражение в скобках.')

    answer = read(0)
    if p!=len(s):
        raise ValueError('Проверьте знаки операций и скобки в формуле.')
    return answer


def truth(tree, assignment):
    if isinstance(tree,str):
        return bool(int(assignment[tree]))
    op = tree[0]
    x = truth(tree[1],assignment)
    if op=='!':
        return not x
    y = truth(tree[2],assignment)
    return {'&':x and y,'|':x or y,'^':x!=y}[op]


def variables(tree):
    if isinstance(tree,str):
        return {tree}
    return set.union(*(variables(child) for child in tree[1:]))


def truth_table(tree):
    names = ''.join(sorted(variables(tree)))
    t = ''.join(str(int(truth(tree,dict(zip(names,x))))) for x in product((0,1),repeat=len(names)))
    return names,t


def inverse(p):
    require(set(p)==set(ID) and len(p)==7)
    return ''.join(str(p.index(i)) for i in ID)


def cycle5(p):
    if set(p)!=set(ID) or len(p)!=7 or p[5:]!='56':
        return False
    v = 0
    for i in range(1,6):
        v = int(p[v])
        if not v:
            return i==5
    return False


@lru_cache(maxsize=1)
def commutators():
    cycles = [''.join(p)+'56' for p in permutations('01234') if cycle5(''.join(p)+'56')]
    result = {}
    for a,b in product(cycles,repeat=2):
        c = compose(compose(a,b),compose(inverse(a),inverse(b)))
        if cycle5(c):
            result.setdefault(c,(a,b))
    require(len(result)==len(cycles)==24)
    return result


def reverse(program):
    return [Letter(s.name,inverse(s.zero),inverse(s.one)) for s in reversed(program)]


def negate(program, target):
    # The input program gives inverse(target) on truth and ID on false.
    end = program[-1]
    program[-1] = Letter(end.name,compose(end.zero,target),compose(end.one,target))
    return program


def binary_tree(tree):
    """Eliminate XOR. Its expansion must be counted in the depth bound."""
    if isinstance(tree,str):
        return tree
    op = tree[0]
    a = binary_tree(tree[1])
    if op=='!':
        return ('!',a)
    b = binary_tree(tree[2])
    if op=='^':
        return ('|',('&',a,('!',b)),('&',('!',a),b))
    return (op,a,b)


def dimensions(tree):
    if isinstance(tree,str):
        return 0,1
    d,n = dimensions(tree[1])
    if tree[0]=='!':
        return d,n
    e,m = dimensions(tree[2])
    return max(d,e)+1,2*(n+m)


def compile_tree(tree, target=TARGET):
    if not cycle5(target):
        raise ValueError('Нужен цикл пяти состояний.')

    def build(x,g):
        if isinstance(x,str):
            return [Letter(x,ID,g)]
        if x[0]=='!':
            return negate(build(x[1],inverse(g)),g)
        if x[0]=='|':
            return negate(build(('&',('!',x[1]),('!',x[2])),inverse(g)),g)
        require(x[0]=='&')
        a,b = commutators()[g]
        left,right = build(x[1],a),build(x[2],b)
        return left+right+reverse(left)+reverse(right)

    parsed = binary_tree(tree)
    d,n = dimensions(parsed)
    result = build(parsed,target)
    require(n==len(result) and n<=4**d)
    return tuple(result)


def compile_formula(text):
    return compile_tree(parse(text))


def layers(max_length):
    """Products of the two reversible vacancy positions, in binary order."""
    moves = {}
    layer = [ID.encode()]
    for d in range(1,max_length+1):
        for p in set(layer):
            if p not in moves:
                moves[p] = p.translate(gap.TRANS[0]),p.translate(gap.TRANS[2])
        layer = [x for p in layer for x in moves[p]]
        yield d,layer


def witness_pairs(d, layer):
    candidates = {}
    masks = tuple(sum(1<<j for j in c) for c in combinations(range(d),4))
    targets = {p.encode():{compose(p,c).encode() for c in commutators()}
               for p in (''.join(t)+'56' for t in permutations('01234'))}
    for i,p in enumerate(layer):
        if p not in targets or not targets[p]:
            continue
        need = targets[p]
        for m in masks:
            q = layer[i^m]
            if q in need:
                need.remove(q)
                candidates[p,q] = (i,i^m)
                if not need:
                    break
    return candidates


def limits():
    return tuple(2880-len(witness_pairs(d,layer)) for d,layer in layers(18) if d>=4)


@lru_cache(maxsize=1)
def codebook():
    d,last = next((d,w) for d,w in layers(18) if d==18)
    pairs = witness_pairs(d,last)
    result = {}
    for (a,b),(x,y) in pairs.items():
        w,z = (format(v,'018b').replace('1','2') for v in (x,y))
        f,g = a.decode(),b.decode()
        require(gap.table(w)==f and gap.table(z)==g)
        require(sum(p!=q for p,q in zip(w,z))==4)
        result[f,g] = w,z
    require(len(result)==2880)
    return result


def adapt(letter):
    """Four vacancy switches per logical query, optimal for these pairs."""
    return Letter(letter.name,*codebook()[letter.zero,letter.one])


if __name__ == '__main__':
    print('Missing conditional pairs at lengths 4..18',limits())
    p = compile_formula('(A & B) | !C')
    print('Letters',len(p),'relative five-cycles',len(codebook()))
    for v in product((0,1),repeat=3):
        q = dict(zip('ABC',v))
        print(v,evaluate(p,q),len(launch(p,q)))
