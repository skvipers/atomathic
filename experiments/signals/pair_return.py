"""R387, R395–399, R401, R404–405. Queries with simultaneous return.

All witnesses are checked in Python. Use --verify for the complete C++17
graph, including unbounded delays, relative phases and translations.
"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from experiments.paths import NATIVE
from experiments.matter.formation import BLOCKS
from experiments.signals.length_probe import measure
from experiments.matter.m_counter import A, PLUS, block
from experiments.signals.pulse_budget import level, require
from experiments.signals.renewal import STRIP

SOURCE = NATIVE / 'pair_return.cpp'


def bits(times, length):
    require(all(0 <= t < length for t in times))
    return ''.join('1' if i in times else '0' for i in range(length))


THREE = bits((0, 3, 12, 14, 19, 22, 26), 36)
FOUR = bits((4, 13, 19, 26, 40, 50, 51, 53, 55), 66)
FIVE = bits((4, 5, 11, 13, 15, 26, 35, 47, 53), 71)
SIX = bits((4, 7, 11, 23, 29, 48, 49, 58, 60), 77)
TRIPLES = {1: THREE, 2: FOUR, 3: FIVE, 4: SIX}
MIXED = bits((0, 4, 8, 11, 16, 20), 26)
QUAD_MIXED = bits((0, 6, 12, 15, 21, 26, 38, 43, 46, 56), 64)
QUAD = bits((0, 4, 7, 10, 15, 18, 34, 44, 45, 47, 49), 60)
FIVE_MIXED = FIVE[:67]+bits((3, 7, 13, 17), 24)
FIVE_DRIFT = bits((0, 6, 9, 17, 28, 30, 33, 52, 58, 71, 74, 83, 86, 96), 114)
QUINT = bits((0, 3, 13, 23, 25, 26, 29, 35, 40, 43, 65, 77, 82, 85, 95), 101)
QUAD_BITS = QUINT[:59]+QUINT[65:]  # remove one full free period for lengths 1..4

# No promise on m. Distinguish the three classes 1, 2 and >=3.
LIMIT_MIXED = bits((0, 2, 11, 14, 17, 21, 26, 34, 38), 44)
LIMIT = bits((0, 2, 11, 13, 16, 19, 27, 35, 38, 42), 54)
IS_ONE_DRIFT = bits((0, 6, 12, 14, 21, 29), 36)
IS_ONE = bits((0, 2, 11, 13, 16, 19, 26, 27), 36)
IS_TWO_MIXED = bits((0, 3, 8, 14, 16, 21, 24), 32)
IS_TWO = bits((0, 2, 11, 13, 15, 18, 23, 26, 30), 42)
PAIR = {
    1: bits((4, 7, 11), 23),
    2: bits((0, 3, 15, 18, 25), 35),
    3: bits((0, 6, 10, 13, 20, 26, 29), 53),
    4: SIX,
    5: SIX,
}
MASS = {
    1: bits((0, 4), 6),
    2: bits((0, 3), 12),
    3: bits((0, 3, 15, 20, 23, 39), 41),
    4: bits((0, 3, 13, 22, 24, 27, 43), 45),
    5: SIX,
    6: bits((1, 6, 9, 11, 14, 30, 48, 54, 66, 72), 74),
}


def shifted(word, amount):
    """Known lower bound on m. Remove this many leading M, then put them back."""
    if not amount:
        return word
    return '00'+STRIP*amount+'0000'+word+PLUS*amount


def query(start, size=2, mass=False):
    """No branching: all tapes in the indicated interval get exactly this word."""
    if type(start) is not int or start < 1 or type(size) is not int or not 2 <= size <= 5:
        raise ValueError('Expected positive start and two to five lengths')
    if size >= 4:
        return shifted(QUAD if size == 4 else QUINT, start-1)
    if size == 2:
        if mass and start in MASS:
            return MASS[start]
        return PAIR[start] if start <= 5 else shifted(SIX, start-5)
    return TRIPLES[start] if start <= 4 else shifted(SIX, start-4)


def replay(start, size, word, repeats=1, strict=True):
    """Confirm complete output histories and common translation in the strict case."""
    histories, offsets = [], set()
    for n in range(start, start+size):
        d = measure(n, word)
        require(d['end'] == len(word) and level(n, d['molecules'], d['units']) >= 1)
        histories.append(tuple(d['response']))
        if strict:
            offset = d['molecules'][0][0]
            offsets.add(offset)
            require(d['final'] == '0'*offset+A*n)
            if repeats > 1:
                result = measure(n, word*repeats)
                require(result['final'] == '0'*(repeats*offset)+A*n)
                require(result['response'] == [j*len(word)+t
                                               for j in range(repeats) for t in d['response']])
    require(len(set(histories)) == size)
    if strict:
        require(len(offsets) == 1)
    return histories, next(iter(offsets), None)


def universal(word, cases, stable=4):
    """Prove the table for infinitely many positive lengths by a stable cut.

    A case specifies (offset, phase, output times). The last case repeats.
    We compare complete configurations, including all possible trailing cells.
    """
    require(1 <= len(cases) < stable and not set(word)-set('01'))
    head, h = '', word
    for m in range(1, stable+1):
        previous = h
        tile, h = block(A, h)
        head += tile
        tail, out = block('0'*(len(word)+1), h)
        offset, phase, times = cases[min(m, len(cases))-1]
        expect = '0'*offset+BLOCKS[phase]*m
        require((head+tail).rstrip('0') == expect.rstrip('0'))
        require(out == bits(times, len(word)))
        if m == stable:
            # From m-1 to m insert inside the uniform train, exactly at
            # the cut after m-1 unprocessed input blocks. The tail repeats.
            cut = 4*(m-1)
            require(h == previous and offset <= cut <= offset+4*(m-1))
            require(tile == expect[cut:cut+4])
    return True


def thresholds():
    universal(IS_ONE_DRIFT, [(4, 4, (21, 22, 23)), (5, 4, ())])
    universal(IS_ONE, [(5, 4, (22, 23)), (5, 4, ())])
    universal(IS_TWO_MIXED, [(12, 2, ()), (5, 0, (25,)), (5, 0, ())])
    universal(IS_TWO, [(8, 4, (31,)), (7, 4, ()), (7, 4, (31,))])
    universal(LIMIT_MIXED, [(5, 1, (35,)), (5, 0, (30,)), (5, 0, ())], 5)
    universal(LIMIT, [(7, 4, (22, 23, 43)), (7, 4, ()), (7, 4, (43,))])
    return True


def tier_of(start, size, word):
    """Score settled shapes separately from output discrimination."""
    phases, offsets = set(), set()
    for m in range(start, start+size):
        d = measure(m, word)
        require(d['end'] == len(word))
        k = level(m, d['molecules'], d['units'])
        require(k >= 1)
        if k == 1:
            return 1
        offset, phase = d['molecules'][0]
        phases.add(phase)
        offsets.add(offset)
    return 2 if len(phases)>1 else 3 if len(offsets)>1 else 4


def audit():
    # A shift is a common change of origin for all members of a promised interval.
    require(block(A, '00') == ('2000', '00'))
    require(block('2000', STRIP) == ('0000', '000000'))
    require(block('2000', '0'*6) == ('2000', '0'*6))
    require(block('2000', '0000') == (A, '0000'))
    for i, count in ((1, 3), (4, 3)):
        word = query(i, count)
        histories, shift = replay(i, count, word, repeats=3)
        require((histories, shift) == (([(25,), (11, 18), ()], 4) if i == 1
                                      else ([(48,), (45,), ()], 7)))
    thresholds()
    for count, word in ((3, MIXED), (4, QUAD_MIXED), (5, FIVE_MIXED), (5, FIVE_DRIFT)):
        replay(1, count, word, strict=False)
        require(tier_of(1, count, word) == (3 if word == FIVE_DRIFT else 2))
    require(replay(1, 4, QUAD, 3) == ([(5,), (26, 37, 38), (29, 30, 31), ()], 8))
    require(replay(1, 4, QUAD_BITS, 3) == (
        [(45, 46, 47, 60, 90), (11, 16, 17, 60, 90), (64, 65, 90), (17, 18, 90)], 9))
    require(replay(1, 5, QUINT, 3) == (
        [(45, 46, 47, 66, 96), (11, 16, 17, 66, 96), (70, 71, 96), (17, 18, 96), (96,)], 9))
    require(replay(2, 3, FOUR, 3) == ([(32, 43, 44), (35, 36, 37), ()], 8))
    require(replay(3, 3, FIVE, 3) == ([(36,), (33,), ()], 7))
    for m in range(1, 7):
        replay(m, 2, query(m), repeats=3)
        replay(m, 2, MASS[m], strict=False)
    return True


def exclude(exe, start, count, budget, tier, mask=None, two_bits=False):
    """Bit j*(j-1)/2+i (i<j) requires the answers of tapes i and j to differ."""
    if mask is None:
        mask = (1 << (count*(count-1)//2))-1
    args = [start, count, budget, tier, mask]
    if two_bits:
        args.append('--two-bits')
    line = subprocess.check_output([str(exe), *map(str, args)], text=True)
    tag, price, expanded, tapes, word = line.split()
    print(*args, tag, expanded, tapes, flush=True)
    require(tag == 'closed' and int(price) == budget and word == '-')
    require(int(expanded)>0 and int(tapes)>count)


def verify():
    audit()
    with TemporaryDirectory() as root:
        exe = Path(root)/'pair_return.exe'
        subprocess.run(['g++', '-O3', '-std=c++17', str(SOURCE), '-o', str(exe)], check=True)
        for start in range(1, 7):
            exclude(exe, start, 2, MASS[start].count('1')-1, 1)
            exclude(exe, start, 2, query(start).count('1')-1, 2)
        exclude(exe, 1, 3, 5, 2)
        exclude(exe, 1, 3, 6, 3)
        exclude(exe, 2, 3, 8, 2)
        # Both remaining triples contain the pair 4,5, which needs nine pulses.
        exclude(exe, 1, 4, 9, 2)
        exclude(exe, 1, 4, 10, 3)
        for budget, tier in ((12, 2), (13, 3), (14, 4)):
            exclude(exe, 1, 5, budget, tier)
        # Lower bounds for all lengths: return 1..5, discriminate only a
        # subset. No requirement about the remaining replies is imposed.
        for mask, minima in ((1, (6, 6, 8)), (4, (7, 9, 10)), (7, (9, 10, 10))):
            for tier, minimum in enumerate(minima, 2):
                exclude(exe, 1, 5, minimum-1, tier, mask)
        exclude(exe, 1, 4, 14, 4, two_bits=True)
    return True


if __name__ == '__main__':
    if '--verify' in sys.argv:
        verify()
    else:
        audit()
    for n in range(1, 7):
        print(n, MASS[n].count('1'), query(n).count('1'), replay(n, 2, query(n)))
    for size in (3, 4, 5):
        word = query(1, size)
        print('1..', size, word.count('1'), replay(1, size, word))
