"""R388, R390–391. Adaptive readout with exact reconstruction of A^m.

controller() has no access to the tape or its length. It yields the next
input bit and is sent only the output bit for that step. All times are u.
"""
from experiments.matter.inverter import sweep
from experiments.signals.length_probe import FEWER, AFTER, certify, decode_fewer
from experiments.matter.m_counter import A, EVEN_MINUS, PLUS, audit as check_commands, block

PREP = '01100101000100'
MARK = '2020221'
STRIP = '100000'
REUSE = ('0100010000100100000000000', '0000100000100000000001000000', '10100000000000')
TAILS = ('20000002', '2000000002121', '200000000000012202')
KEPT = (3, 3, 2)
OFFSETS = (2, 3, 13)
MODES = ('counter', 'mark', 'wave')


def require(ok):
    if not ok:
        raise ArithmeticError('Adaptive reconstruction certificate failed')


def forecast(m, mode='mark'):
    """Cost through complete return to A^m. Constant number of integer operations."""
    if type(m) is not int or m < 1 or mode not in MODES:
        raise ValueError('Expected positive M count and a known protocol')
    if mode == 'counter':
        pulses, end, shift, known = 9*m-2, 42*m-18, 7*m-1, 24*m-1
    elif mode == 'mark':
        pulses, end, shift, known = 3*m+5, 24*m+15, 5*m+4, 6*m+28
    elif m <= 2:
        pulses, end, shift, known = 15+2*m, 51+15*m, 13, 59
    else:
        q, r = divmod(m-3, 3)
        pulses = 2*m+q+(14, 13, 14)[r]
        end = 18*m+12*q+(42, 45, 49)[r]
        shift = 11+12*q+OFFSETS[r]+m-KEPT[r]
        known = 66+6*q
    # The last PLUS or REUSE[0] has eleven trailing zeros. For a single
    # molecule the three terminal words end in different numbers of zeros.
    wait = 11 if m >= 2 else {'counter': 3, 'mark': 6, 'wave': 2}[mode]
    return dict(pulses=pulses, steps=end, duration=end-wait, shift=shift, known=known)


def controller(mode='mark'):
    """Streaming replies only. A silent wait also consumes a diagonal step."""
    def send(word):
        answer = []
        for i, c in enumerate(word):
            if (yield int(c)):
                answer.append(i)
        return answer

    if mode == 'counter':
        m = 1
        while (yield from send(EVEN_MINUS)):
            m += 1
        kept = 1
    elif mode == 'mark':
        require(not (yield from send(PLUS+PREP)))
        m = 1
        while True:
            out = yield from send('100')
            if out:
                require(out == [2])
                break
            require(not (yield from send('000')))
            m += 1
        require(not (yield from send('0000')))
        kept = 1
    elif mode == 'wave':
        early = yield from send(FEWER+'0')
        if early:
            m = decode_fewer(early[-1])
            require(m in (1, 2))
            require(not (yield from send('000100' if m == 1 else '100')))
            kept = 1
        else:
            t = len(FEWER)+1
            while not (yield 0):
                t += 1
            tail = yield from send('00')
            last = t+1+tail[-1] if tail else t
            m = decode_fewer(last)
            q, r = divmod(m-3, 3)
            require(t == 64+6*q)
            require(not (yield from send('0000')))
            for _ in range(q):
                require(not (yield from send(STRIP)))
            require(not (yield from send(REUSE[r])))
            kept = KEPT[r]
    else:
        raise ValueError('Unknown readout mode')
    for _ in range(m-kept):
        require(not (yield from send(PLUS)))
    return m


def experiment(m, mode='mark', capture=False):
    """Connect the blind controller to a hidden tape. Check the end independently."""
    expected = forecast(m, mode)
    state = A*m
    rows = [state] if capture else []
    inputs, outputs = [], []
    reader = controller(mode)
    bit = next(reader)
    for t in range(expected['steps']+1):
        if bit:
            inputs.append(t)
        state, out = sweep(state, bit)
        if capture:
            rows.append(state)
        if out:
            outputs.append(t)
        try:
            bit = reader.send(out)
        except StopIteration as result:
            require(result.value == m and t+1 == expected['steps'])
            require(len(inputs) == expected['pulses'] and state == '0'*expected['shift']+A*m)
            require(inputs[-1]+1 == expected['duration'])
            return dict(count=result.value, final=state, rows=rows, inputs=inputs,
                        outputs=outputs, **expected)
    raise ArithmeticError('Protocol did not terminate on schedule')


def open_cut(s, word):
    z, h = block(s+'0'*(len(word)+1), word)
    require('2' not in h)
    return z.rstrip('0'), [i for i, c in enumerate(h) if c == '1']


def audit():
    """Only finite block identities, including the repeat step for arbitrary m."""
    check_commands()
    # PLUS produces at least two M. The second and every further tile emit
    # the same history. Thus exactly the last two M get a different phase.
    first, h = block(A, PREP)
    second, k = block(A, h)
    require(first == '0000' and second == '0020')
    require(block(A, k) == (second, k))
    require(open_cut(A, PREP) == ('00000002', []))
    require(open_cut(A*2, PREP) == ('000000'+MARK, []))
    require(block('2000', STRIP) == ('0000', '000000'))
    require(block('2000', '000000') == ('2000', '000000'))
    require(open_cut(MARK, '000000') == (MARK, []))
    require(open_cut(MARK, '1000000') == ('00'+A, [2]))

    # FEWER proof includes the prefix, period and terminal responses.
    certify(FEWER, 3, {1: 37, 2: 59})
    require(open_cut(A, FEWER+'0') == ('0'*13+'1202', [19, 37]))
    require(open_cut(A*2, FEWER+'0') == ('0'*12+'12', [58, 59]))
    require(open_cut('1202', '000100') == (A, []))
    require(open_cut('12', '100') == (A, []))
    require(block('200'+'2020'*3, '0'*6) == ('2'+'0'*11+'200', '0'*6))
    require(block('200000000000', '0'*6) == ('200000000000', '0'*6))
    require(block('200000000000', STRIP) == ('0'*12, '0'*6))
    for r, trace in enumerate(([5], [5, 6, 7], [5, 6])):
        base = '200'+'2020'*r+AFTER
        require(open_cut(A*(3+r), FEWER) == ('0'*11+base.rstrip('0'), []))
        require(open_cut(base, '0'*12) == (TAILS[r], trace))
        require(open_cut(TAILS[r], '0'*6) == (TAILS[r], []))
        require(open_cut(TAILS[r], REUSE[r]) == ('0'*OFFSETS[r]+A*KEPT[r], []))
    return True


if __name__ == '__main__':
    audit()
    for m in (1, 2, 3, 10, 48, 200, 10**6):
        print(m, *(forecast(m, mode) for mode in MODES))
