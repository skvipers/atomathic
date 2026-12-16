"""R565, R567, R574–575. Fixed and adaptive readout of one free carrier.

Indices into a query or its output are zero-based. A varying position
is any column of the seven output strings containing both 0 and 1.
It need not be sampled. These counts are not entropy estimates.
"""
from functools import lru_cache
from itertools import product

from experiments.machines.clean_machine import READ, STATES, index
from experiments.machines.eraser import fire
from experiments.signals.read_bound import require

# Key = maximum samples. Value = binary query and fixed sample positions.
DECIDE = {
    6:('11011111',(1,3,4,5,6,7)),
    5:('100100000010111',(3,10,12,13,14)),
    4:('110010010000001001111',(1,14,17,20)),
    3:('101000100010001001001000010000000001000100110010100000011',(42,55,56)),
}
CLEAR = {
    6:(READ,(1,3,4,6,7,8)),
    5:('1001000000101111',(3,10,12,13,14)),
    4:('11001001000000100100111',(1,14,17,22)),
    3:('100010001001001001001001001000010000110000001100010010011011',(49,56,58)),
}
# Minimize the number of varying positions, without bounding the time.
QUIET = {
    6:CLEAR[6],
    5:('1001000000101000001001',(3,10,12,18,21)),
    4:('10010000001100011001000000101000001',(3,10,26,28)),
    3:('101010000000001010100000000001000001000100110000000000000010010000001110000100001',
       (43,68,80)),
}
BEFORE = {
    6:DECIDE[6], 5:DECIDE[5],
    4:('1001000000100000100100000011',(3,10,26,27)),
    3:('101010000000001010100000000001000001000100110001100100000011',(43,58,59)),
}
# A fixed query. Only the next measurement time depends on earlier bits.
STEM = '100010001001001001000100000000000110010000001'
ADAPT = {
    False:(STEM+'001111',{'':44,'0':48,'00':50,'01':49,'1':45,'10':46}),
    True:(STEM+'001101111',{'':44,'0':48,'00':53,'01':49,'1':45,'10':46}),
}
# With four measurements, reaching 22 steps requires changing the input.
# Each node holds the input fragment up to the next sample. A leaf
# supplies only the erasing suffix and has no more measurements.
FOUR = {
    '':('1001',True), '1':('',False),
    '0':('0010010000001',True), '01':('0',True),
    '010':('',False), '011':('01',False),
    '00':('001',True), '001':('0',True),
    '0010':('',False), '0011':('1',False),
    '000':('11',True), '0000':('',False), '0001':('',False),
}


def contacts(query, taps, i):
    """Fixed taps, or a dict choosing the next tap from the sampled prefix."""
    s,y = fire(STATES[index(i)],query)
    if isinstance(taps,dict):
        sample = ''
        pos = []
        while sample in taps:
            t = taps[sample]
            require(not pos or pos[-1]<t)
            pos.append(t)
            sample += y[t]
    else:
        pos = list(taps)
        require(pos==sorted(set(pos)) and min(pos)>=0)
        sample = ''.join(y[t] for t in pos)
    return s,y,tuple(pos),sample


def characterize(record, clear=True):
    k,taps = record
    require(not set(k)-set('01'))
    cases = [contacts(k,taps,i) for i in range(7)]
    if clear:
        require(not any(s for s,*_ in cases))
    codes = tuple(v for *_,v in cases)
    require(len(set(codes))==7)
    require(not any(x!=y and x.startswith(y) for x in codes for y in codes))
    variation = tuple(j for j,m in enumerate(zip(*(y for _,y,*_ in cases)))
                      if len(set(m))>1)
    return len(k),max(len(v) for v in codes),len(variation),codes


def feedback(i):
    s = STATES[index(i)]
    query = y = code = ''
    taps = []
    while True:
        k,take = FOUR[code]
        s,a = fire(s,k)
        query += k
        y += a
        if not take:
            require(not s)
            return query,y,tuple(taps),code
        taps.append(len(query)-1)
        code += y[-1]


@lru_cache(maxsize=1)
def certificate():
    for table,clean,values in ((DECIDE,False,(57,21,15,8)),(CLEAR,True,(60,23,16,9)),
                               (BEFORE,False,(15,8,6,6)),(QUIET,True,(17,10,6,6))):
        for i,k in enumerate(range(3,7)):
            length,m,width,_ = characterize(table[k],clean)
            require(m==k and (width if table is QUIET or table is BEFORE else length)==values[i])
    for clean in (False,True):
        require(characterize(ADAPT[clean],clean)[:2]==(51+3*int(clean),3))
    v = [feedback(i) for i in range(7)]
    require(len({x[-1] for x in v})==7)
    require(max(len(x[0]) for x in v)==22 and max(len(x[-1]) for x in v)==4)
    for k in map(''.join,product('01',repeat=8)):
        outcomes = [fire(s,k) for s in STATES]
        require(any(s for s,y in outcomes) or len({y for s,y in outcomes})<7)
    return True


if __name__ == '__main__':
    certificate()
    for i in (6,5,4,3):
        print(i,characterize(CLEAR[i]),characterize(QUIET[i]))
    for i in range(7):
        print(i,contacts(*ADAPT[True],i)[2:],feedback(i))
