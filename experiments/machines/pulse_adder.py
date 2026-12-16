"""R503, R508, R510, R512–516. A single-pulse, spatial ripple-carry adder.

Each bit of the horizontal binary seed is fixed or depends on a single
input bit. The answer can be read from one ordinary horizontal frame.
The independent horizontal simulator does not use any arithmetic templates.
"""
from functools import lru_cache
from itertools import combinations, product

from experiments.matter.formation import split
from experiments.signals.interval_code import verify_chunk
from experiments.matter.inverter import frames
from experiments.matter.m_counter import block
from experiments.signals.read_bound import require

# Lowercase letters are the bit itself, capitals its complement.
TEMPLATE = '0000BB11B11bbbb0B11BB010B0B0b0bba01A0aBb100bA010'
HEADER = '000000001000000100'
START = ('0100','0001')
X = ('11','10')
Y = ('0110200011112121120000','0221012020101022020000')
END = '000021000'
IDLE = '000000'


def bit(x):
    if type(x) is not int or x not in (0,1):
        raise ValueError('Ожидается один бит.')
    return x


def fragment(a,b):
    bit(a)
    bit(b)
    return TEMPLATE.translate(str.maketrans('aAbB',f'{a}{1-a}{b}{1-b}'))


def width(a,b,n=None):
    if any(type(x) is not int or x<0 for x in (a,b)):
        raise ValueError('Введите два неотрицательных целых числа.')
    required = max(1,a.bit_length(),b.bit_length())
    if n is not None and (type(n) is not int or n < required):
        raise ValueError('Недостаточно разрядов.')
    return required if n is None else n


def seed(a,b,n=None,carry=0,subtract=False):
    """No addition, comparison between operands or carry calculation here."""
    n = width(a,b,n)
    bit(carry)
    if type(subtract) is not bool or subtract and carry:
        raise ValueError('Для вычитания входной перенос задан схемой.')
    left = format(a, f'0{n}b')
    right = format(b,f'0{n}b')
    if subtract:
        right = right.translate(str.maketrans('01','10'))
        carry = 1
    parts = (fragment(int(x),int(y)) for x,y in zip(left,right))
    return HEADER+''.join(parts)+START[carry]


def first(n):
    if type(n) is not int or n < 1:
        raise ValueError('Число разрядов должно быть положительным.')
    return 36*n+13


def sampled(row, h, n, occupancy=False):
    """Read the actual cells. Occupancy needs no knowledge of h mod 6.

    Coordinates are measured relative to x=h. The receiver still needs
    spatial registration, the number of bits, and a sufficiently late frame.
    """
    if h < first(n):
        raise ValueError('Кадр раньше гарантированного результата.')
    if occupancy:
        result = [int(h+5 in row)]
        for j in range(1,n+1):
            x = h+48*j
            result.append(int(x-3 in row or not (x+5 in row or x-4 in row)))
    else:
        if (h-first(n))%6:
            raise ValueError('Для чтения одной клеткой нужен правильный полутакт.')
        result = [row.get(h+48*j,0) for j in range(n+1)]
        require(all(c in (0,1) for c in result))
    return ''.join(map(str,result))


def decode(bits, subtract=False):
    if not subtract:
        return int(bits,2)
    # The leading bit is one iff no borrow was necessary.
    return int(bits[1:],2)-(0 if bits[0]=='1' else 1 << (len(bits)-1))


def simulate(a,b,n=None,carry=0,subtract=False,late=0):
    """Only original alternating disjoint-pair updates on an unbounded line."""
    n = width(a,b,n)
    if type(late) is not int or late < 0:
        raise ValueError('Ожидается неотрицательный сдвиг кадра.')
    initial = seed(a,b,n,carry,subtract)
    h = first(n)+late
    for row in frames(initial,h):
        pass
    answer = sampled(row,h,n,occupancy=bool(late%6))
    return decode(answer,subtract)


def local(a,b,c):
    """Small constant rectangle at one bit, after omitting full idle periods."""
    incoming = START[bit(c)][1::2]+'0'*14
    return block(X[bit(a)]+Y[bit(b)], incoming)


def footprint(w):
    """Ignore the absolute phases but preserve the locations of all products."""
    ms,units = split(w)
    return tuple(i for i,_ in ms), tuple(units)


@lru_cache(maxsize=1)
def signatures():
    codes = {}
    for a,b,c in product(range(2),repeat=3):
        w,_ = local(a,b,c)
        shape = footprint(w)
        require(codes.setdefault(shape,(a+c,b)) == (a+c,b))
    require(len(codes)==6)
    return codes


def recover(residue, n, carry=0):
    """The aligned final diagonal, including its cap. No input values or clock."""
    bit(carry)
    if len(residue)!=24*n+9:
        raise ValueError('Wrong number of cells')
    a = b = 0
    for j in range(n):
        k,y = signatures()[footprint(residue[24*j:24*j+24])]
        x = k-carry
        require(x in (0,1))
        a |= x << j
        b |= y << j
        carry = int(k+y>=2)
    require(footprint(residue[-9:])==(((5,),()) if carry else ((),(5,))))
    return a,b


def cascade(a,b,n=None,carry=0):
    """The physical output bits of section j enter section j+1 directly."""
    n = width(a,b,n)
    wire = START[bit(carry)][1::2]+'00'
    bits, residue = [], []
    for j in range(n):
        w = X[a>>j&1]+Y[b>>j&1]
        final,y = block(w,wire+'0'*12)
        require(not y[:12].strip('0'))
        wire = y[12:]
        bits.append(final[8])
        residue.append(final)
    cap, y = block(END,wire)
    require(y=='0000')
    residue.append(cap)
    # The cap and all earlier parts are now on one common diagonal, since
    # their different amounts of further idle time are multiples of six.
    return cap[8]+''.join(reversed(bits)), ''.join(residue)


def variants():
    """R509. Short lookup and R511. Two independent sections with a pulse seam."""
    short = ('20201010002020','11011001110001','20200101102121')
    first_half = ('11111001','10111001')
    second_half = ('11011021211111221012121010110111111001',
                   '11020001210010102020000010110111111001')
    for w in short+first_half+second_half:
        require(block(w,IDLE) == (w,IDLE))
    for a,b,c in product(range(2),repeat=3):
        value = a+b+c
        wire = START[c][1::2]
        s,h = block(short[a+b],wire+'0'*17)
        require(s[1]==str(value%2) and h.index('1')==12+int(value>=2))
        require(h.count('1')==1 and '2' not in h and block(s,IDLE)==(s,IDLE))
        x,h = block(first_half[a],wire+'0'*34)
        require(h.index('1')==8+a+c and h.count('1')==1 and '2' not in h)
        y,h = block(second_half[b],h)
        require(y[8]==str(value%2) and h.index('1')==30+int(value>=2))
        require(h.count('1')==1 and '2' not in h and block(x+y,IDLE)==(x+y,IDLE))
    return True


def _horizontal(s, t):
    """A horizontal frame of one final free section at h=t (local origin)."""
    row = {}
    # Sample right movers at u=h-v, and left movers produced at the same u.
    # A full period lets us obtain all needed time offsets via the cell rule.
    for j in range(6):
        w,_ = block(s,'0'*j)
        for v in range(len(s)):
            if (t-v)%6!=j:
                continue
            if w[v]!='0':
                row[2*v] = w[v]
            _,h = block(w[:v],'0')
            if h != '0':
                row[2*v-1] = h
    return row


def decodability():
    """Compare every pair of horizontal positions with a three-cell reader."""
    rows = (set(),set())
    for a,b,c in product(range(2),repeat=3):
        digit = (a+b+c)%2
        w,_ = local(a,b,c)
        for t in range(6):
            row = _horizontal(w,t)
            observed = 19 in row or not (11 in row or 20 in row)
            require(observed==digit)
            rows[digit].add(''.join(row.get(i,'0') for i in range(48)))
    for i,j in combinations(range(48),2):
        z,o = ({(s[i],s[j]) for s in group} for group in rows)
        require(bool(z&o))
    return tuple(map(len,rows))


@lru_cache(maxsize=1)
def certificate():
    """Finite identities sufficient for induction on the number of bits."""
    verify_chunk(HEADER,END,0)
    require(len(HEADER)==18 and HEADER.count('1')==2)
    for a,b in product(range(2),repeat=2):
        bits = fragment(a,b)
        w = X[a]+Y[b]
        require(len(bits)==48 and bits.count('1')==21)
        verify_chunk(bits,w,0)
        for c in (0,1):
            s,h = local(a,b,c)
            value = a+b+c
            leading = START[c][1::2]
            head,early = block(X[a],leading)
            head2,loop = block(head,IDLE)
            require(head2==head and early+loop==('0'*(a+c)+'021'*3)[:8])
            require(block(w,leading+'0'*8)[0][8]==str(value%2))
            require(h=='0'*12+('0100' if value>=2 else '1000'))
            require(s[8]==str(value%2))
            require(block(s,IDLE)==(s,IDLE))
            require(split(s) is not None)
    for c in (0,1):
        wire = START[c][1::2]+'00'
        require(wire == ('0100' if c else '1000'))
        cap,h = block(END,wire)
        require(h=='0000' and cap[8]==str(c))
        require(block(cap,IDLE)==(cap,IDLE))
        for t in range(6):
            require((11 in _horizontal(cap,t))==bool(c))
        observed = ''.join(block(END,(wire+IDLE)[:i])[0][8] for i in range(10))
        require(observed==('0000120000' if c else '0000000000'))
    return len(signatures()),decodability()


def experiment(a=9,b=7,n=4,carry=0,subtract=False):
    """Finite laboratory. Every displayed history comes from frames()."""
    if type(n) is not int or not 1 <= n <= 12:
        raise ValueError('На рисунке помещается от 1 до 12 разрядов.')
    initial = seed(a,b,n,carry,subtract)
    end = first(n)
    rows = []
    for h,row in enumerate(frames(initial,end+11)):
        require(all(h<=x<h+len(initial) for x in row))
        text = ['0']*len(initial)
        for x,value in row.items():
            text[x-h] = str(value)
        rows.append(''.join(text))
        if h >= end:
            bits = sampled(row,h,n,True)
            if (h-end)%6 == 0:
                require(bits == sampled(row,h,n))
    stages = []
    for j in range(n):
        pos = 48*(n-j)
        start = 36*j+1
        # The same horizontal data, along constant-u cuts of a single digit.
        trace = [''.join(rows[start+t+k][pos+16-2*k] for k in range(24))
                 for t in range(17)]
        entered = ''.join(rows[start+t][pos+17] for t in (0,1))
        sent = ''.join(rows[start+36+t][pos-31] for t in (0,1))
        require(entered in ('10','01') and sent in ('10','01'))
        require(trace[-1][8]==bits[n-j])
        require(rows[start+18][pos]==bits[n-j])
        stages.append(dict(trace=trace,arrival=entered.index('1'),
                           outgoing=sent.index('1'),start=start))
    effective = b^((1<<n)-1) if subtract else b
    check,rest = cascade(a,effective,n,1 if subtract else carry)
    require(check==bits and recover(rest,n,1 if subtract else carry)==(a,effective))
    return dict(a=a,b=b,n=n,carry=carry,subtract=subtract,seed=initial,
                end=end,rows=rows,bits=bits,answer=decode(bits,subtract),
                stages=stages,template=TEMPLATE)


if __name__ == '__main__':
    print(certificate())
    for a,b in ((9,7),(15,1),(73,125),(4095,1)):
        print(a,b,cascade(a,b)[0],simulate(a,b),simulate(a,b,subtract=True))
