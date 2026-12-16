"""Inductive certificates for small alphabets in a moving block frame."""
import argparse
import json
from fractions import Fraction
from functools import lru_cache
from itertools import product

from experiments.models.evolution import simulate, validate

ZERO = "0000"
HORIZON = 16


def local_rule(code):
    first, second = ("0" + part for part in code.split("-"))

    def replace(word, table):
        digits = (int(table[int(word[i:i+2], 3)]) for i in range(0, len(word), 2))
        return "".join(f"{d//3}{d%3}" for d in digits)

    @lru_cache(maxsize=1024)
    def step(left, right):
        intermediate = replace(left[1:] + right[:3], first)
        return replace(intermediate[1:-1], second)
    return step


def operation(table):
    n = len(table)
    indices = range(n)
    known = [
        ("XOR" if n == 2 else f"Сложение по модулю {n}", lambda a, b: (a+b) % n),
        ("OR" if n == 2 else "Максимум", max),
        ("AND" if n == 2 else "Минимум", min),
        ("Левый аргумент", lambda a, b: a),
        ("Правый аргумент", lambda a, b: b),
        ("Ноль", lambda a, b: 0),
        (f"Разность по модулю {n}", lambda a, b: (a-b) % n),
        (f"Умножение по модулю {n}", lambda a, b: (a*b) % n),
    ]
    name = next((name for name, f in known if all(
        table[i][j] == f(i, j) for i, j in product(indices, repeat=2))), None)
    return dict(name=name,
                commutative=all(table[i][j] == table[j][i] for i, j in product(indices, repeat=2)),
                associative=all(table[table[i][j]][k] == table[i][table[j][k]]
                                for i, j, k in product(indices, repeat=3)))


def split(row, tick, offset):
    # A full step moves the origin left by two cells. Both offsets are odd.
    start = 2*HORIZON + 2 + offset - 2*tick
    if any(row[:start]):
        return None
    s = "".join(map(str, row[start:].rstrip(b"\0")))
    return [s[i:i+4].ljust(4, "0") for i in range(0, len(s), 4)]


def orbit(prefix, step):
    cycle = []
    current = prefix
    for _ in range(8):
        cycle.append(current)
        current = [step(l, r) for l, r in zip([ZERO] + current, current)]
        if current == prefix:
            return cycle
    return None


def closure(tail, cycle, step):
    # Include even pairs absent in the sample. Reject large closures.
    states = {ZERO, *tail}
    while 2 <= len(states) <= 4:
        left = states | {p[-1] for p in cycle if p}
        expanded = states | {step(a, b) for a in left for b in states}
        if expanded == states:
            return sorted(states)
        states = expanded
    return None


def xor_law(tick, alphabet, cycle, boundary, tail):
    """Solve P(t+T) = P(t) XOR (P(t)<<T) XOR D at powers of two."""
    if any(row not in ([0, 1], [1, 0]) for row in boundary):
        return None
    p = sum(v << i for i, v in enumerate(tail))
    period = len(cycle)
    for T in (1, 2, 4, 8, 16, 32, 64):
        if T < tick or T % period:
            continue
        a = p
        for t in range(tick, T):
            a ^= (a << 1) ^ boundary[(t-tick) % period][0]
        if a.bit_length() > T:
            continue
        d = 0
        for t in range(T, 2*T):
            d ^= (d << 1) ^ boundary[(t-tick) % period][0]
        b = a ^ d
        prefix = "".join(cycle[(T-tick) % period])
        mass = 4 - alphabet[1].count("0")
        slope = Fraction(mass*b.bit_count(), T)
        intercept = len(prefix)-prefix.count("0") + mass*(a.bit_count()-b.bit_count())
        bits = lambda v: format(v, f"0{T}b")[::-1]
        return dict(T=T, A=bits(a), B=bits(b), D=bits(d), slope=str(slope), intercept=intercept)
    return None


def certificate(code, seed, tick, offset, cut, blocks, step):
    prefix, tail = blocks[:cut], blocks[cut:]
    cycle = orbit(prefix, step)
    if not cycle:
        return None
    alphabet = closure(tail, cycle, step)
    if not alphabet:
        return None
    def outputs(left):
        return [alphabet.index(step(left, b)) for b in alphabet]
    table = [outputs(a) for a in alphabet]
    boundary = [outputs(p[-1] if p else ZERO) for p in cycle]
    row = [alphabet.index(b) for b in tail]
    op = operation(table)
    law = xor_law(tick, alphabet, cycle, boundary, row) if op["name"] == "XOR" else None
    return dict(kind="blocks", code=code, seed=seed, tick=tick, offset=offset,
                cut=cut, alphabet=alphabet, table=table, operation=op, cycle=cycle,
                boundary=boundary, tail=row, law=law)


def duplicated(code, seed):
    first, second = code.split("-")
    if first != second or any(int(d) % 4 for d in first):
        return None
    values = [int(d)//4 for d in "0" + first]
    states = {0, *map(int, seed)}
    while True:
        expanded = states | {values[3*a+b] for a in states for b in states}
        if expanded == states:
            break
        states = expanded
    labels = sorted(states)
    table = [[labels.index(values[3*a+b]) for b in labels] for a in labels]
    return dict(kind="pairs", code=code, seed=seed, alphabet=[str(v)*2 for v in labels],
                table=table, operation=operation(table), law=None)


def discover(code, seed):
    validate(code, seed)
    step = local_rule(code)
    best = None
    rank = None
    for t, frame in enumerate(simulate(code, seed, HORIZON)):
        if not t:
            continue
        for offset in (1, -1):
            blocks = split(frame, t, offset)
            if not blocks:
                continue
            for cut in range(min(9, len(blocks))):
                proof = certificate(code, seed, t, offset, cut, blocks, step)
                if not proof:
                    continue
                key = (not proof["law"], len(proof["alphabet"]), cut, t)
                if rank is None or key < rank:
                    best, rank = proof, key
                if key[:3] == (False, 2, 0):
                    return best
    if best and best["law"]:
        return best
    return duplicated(code, seed) or best


def check_law(proof):
    """Reconstruct A and B by running the original rule at T and 2T."""
    law = proof["law"]
    if law is None:
        return True
    T = law["T"]
    if (T not in (1, 2, 4, 8, 16, 32, 64) or T < proof["tick"] or
            T % len(proof["cycle"]) or proof["table"] != [[0, 1], [1, 0]] or
            any(sorted(b) != [0, 1] for b in proof["boundary"])):
        return False
    rows = list(simulate(proof["code"], proof["seed"], 2*T))
    prefix = proof["cycle"][(T-proof["tick"]) % len(proof["cycle"])]
    def read(t):
        i = 4*T+2 + proof["offset"] - 2*t
        word = rows[t][i:]
        head = bytes(map(int, "".join(prefix)))
        if not word.startswith(head):
            raise ValueError
        tail = word[len(head):].rstrip(b"\0")
        if len(tail) > t*4:
            raise ValueError
        s = "".join(map(str, tail)).ljust(t*4, "0")
        return "".join(str(proof["alphabet"].index(s[j:j+4])) for j in range(0, len(s), 4))
    a, ba = read(T), read(2*T)
    b = ba[:T]
    return (ba == b + a and a == law["A"] and b == law["B"] and
            law["D"] == "".join(str(int(x != y)) for x, y in zip(a, b)) and
            Fraction(law["slope"]) == Fraction(sum(v != 0 for v in rows[2*T]) -
                                               sum(v != 0 for v in rows[T]), T) and
            law["intercept"] == sum(v != 0 for v in rows[T]) - T*Fraction(law["slope"]))


def verify(proof):
    """Check the supplied induction base, cycle and every transition, without search."""
    if not isinstance(proof, dict):
        return False
    try:
        code, seed = proof["code"], proof["seed"]
        validate(code, seed)
        if proof["kind"] == "pairs":
            return proof == duplicated(code, seed)
        tick, offset, cut = proof["tick"], proof["offset"], proof["cut"]
        if not (1 <= tick <= HORIZON and offset in (1, -1) and 0 <= cut <= 8):
            return False
        frame = list(simulate(code, seed, HORIZON))[tick]
        blocks = split(frame, tick, offset)
        if not blocks or cut >= len(blocks) or proof["kind"] != "blocks":
            return False
        alphabet, cycle = proof["alphabet"], proof["cycle"]
        if (not 2 <= len(alphabet) <= 4 or alphabet[0] != ZERO or
                sorted(set(alphabet)) != alphabet or not 1 <= len(cycle) <= 8 or
                any(len(w) != 4 or set(w)-set("012") for w in alphabet)):
            return False
        if cycle[0] != blocks[:cut] or proof["tail"] != [alphabet.index(b) for b in blocks[cut:]]:
            return False
        step = local_rule(code)
        for p, q in zip(cycle, cycle[1:] + cycle[:1]):
            if q != [step(l, r) for l, r in zip([ZERO]+p, p)]:
                return False
        table = [[alphabet.index(step(l, r)) for r in alphabet] for l in alphabet]
        boundary = [[alphabet.index(step(p[-1] if p else ZERO, r)) for r in alphabet]
                    for p in cycle]
        return (proof["table"] == table and proof["operation"] == operation(table) and
                proof["boundary"] == boundary and check_law(proof))
    except (ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, AttributeError):
        return False


def binary_code(rule):
    """Translate a binary pair map into a ternary one on the invariant alphabet 0,1."""
    def convert(part):
        x, y, z = ("0134"[int(v)] for v in part)
        return x + "0" + y + z + "0000"
    return "-".join(map(convert, rule.split("-")))


def atlas(seed):
    from experiments.models.worlds import MAPS
    result = {"seed": seed, "tested": 0, "certificates": 0, "laws": {}, "unmatched": []}
    for a, b in product(MAPS, repeat=2):
        rule = a + "-" + b
        proof = discover(binary_code(rule), seed)
        result["tested"] += 1
        if not proof:
            continue
        if not verify(proof):
            raise ArithmeticError(rule)
        result["certificates"] += 1
        if proof["law"]:
            result["laws"][rule] = proof["law"]
        if not proof["operation"]["name"]:
            result["unmatched"].append(rule)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Поиск и проверка конечных доказательств")
    parser.add_argument("code", nargs="?")
    parser.add_argument("seed", nargs="?")
    parser.add_argument("--atlas", metavar="SEED", help="начальная строка из 0 и 1 для всех 4096 правил")
    parser.add_argument("--check", type=argparse.FileType("r", encoding="utf-8-sig"))
    parser.add_argument("--out", type=argparse.FileType("w", encoding="utf-8"))
    args = parser.parse_args()
    if args.check:
        if not verify(json.load(args.check)):
            parser.error("Свидетельство отклонено")
        print("Свидетельство проверено")
    elif args.atlas:
        if set(args.atlas) - set("01") or "1" not in args.atlas or len(args.atlas) > 48:
            parser.error("Нужна двоичная строка длиной до 48 с хотя бы одной единицей")
        print(json.dumps(atlas(args.atlas), ensure_ascii=False, indent=2), file=args.out)
    elif args.code and args.seed:
        result = discover(args.code, args.seed)
        print(json.dumps(result, ensure_ascii=False, indent=2), file=args.out)
    else:
        parser.error("Нужны код и начальная строка или --check")
