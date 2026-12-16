"""Find four-cell encodings of the binary XOR layer of the six-state world."""
import argparse
import json
from itertools import product

from experiments.models.worlds import MAPS, encode, decode, layer

CONTEXTS = list(product((0, 1), repeat=5))
SIZE = 24
WIDTH = SIZE*len(CONTEXTS)
MASK = sum(15 << (i*SIZE) for i in range(len(CONTEXTS)))


def templates():
    for value in range(1, 16):
        active = decode(value, 4)
        src = "".join("00"+"".join((4*"0", active)[i] for i in ctx)+"00" for ctx in CONTEXTS)
        expected = sum(value << (i*SIZE) for i,c in enumerate(CONTEXTS) if c[1] ^ c[2])
        for phase in (0, 1):
            yield active, phase, encode(src) << phase, expected


CASES = list(templates())


def search(code):
    a, b = code.split("-")
    even, odd = layer(a, WIDTH, 0), layer(b, WIDTH, 1)
    matches = []
    for active, phase, state, expected in CASES:
        for period in (1, 2):
            state = odd(even(state))
            for shift in range(-2*period, 2*period+1, 2):
                out = (state >> (10+phase+shift)) & MASK
                if out == expected:
                    matches.append(dict(active=active, phase=phase, period=period, shift=shift))
    return matches


def counterexample(code, active, phase, period, shift):
    """Test a single proposed encoding separately, with explicit context strings."""
    if (len(active) != 4 or encode(active) == 0 or phase not in (0, 1)
            or period not in (1, 2) or shift not in range(-2*period, 2*period+1, 2)):
        raise ValueError("Недопустимая кодировка")
    a,b = code.split("-")
    even, odd = layer(a, SIZE, 0), layer(b, SIZE, 1)
    for ctx in CONTEXTS:
        state = encode("".join(("0000", active)[i] for i in ctx)) << (2+phase)
        for _ in range(period):
            state = odd(even(state))
        pos = 10+phase+shift
        got = decode(state, SIZE)[pos:pos+4]
        want = ("0000", active)[ctx[1]^ctx[2]]
        if got != want:
            return dict(context="".join(map(str,ctx)), got=got, expected=want)
    return None


def atlas():
    result = {}
    for a,b in product(MAPS,repeat=2):
        code = a+"-"+b
        matches = search(code)
        if matches:
            for match in matches:
                if counterexample(code, **match):
                    raise ArithmeticError(code)
            result[code] = matches
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Поиск блочных наблюдателей XOR")
    parser.add_argument("code", nargs="?")
    parser.add_argument("--out", type=argparse.FileType("w", encoding="utf-8"))
    args = parser.parse_args()
    print(json.dumps(search(args.code) if args.code else atlas(), indent=2), file=args.out)
