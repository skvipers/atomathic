"""R631, R644. Exact witnesses for the 96-step reflected walk, in unit steps."""
from collections import Counter
from fractions import Fraction
from itertools import product

from .streams import LENGTH, PERIOD, durations


# Uniform random starting phase on either word. Each four-letter word occurs
# equally often even when a window crosses the end of the written period.
LOW = "0000111101001011"[::-1]


def high_word():
    # Insert 23 copies of each rotation class of four-letter words into
    # a de Bruijn cycle at vertices with matching three-letter context.
    m = 23
    return ("1"*m + "0111"*m + "0" + "0110"*m + "0" + "0100"*m
            + "0" + "0"*m + "010" + "10"*m + "0110101111")


def clips(word):
    loop = word + word[:3]
    return Counter(loop[i:i+4] for i in range(len(word)))


def survival(word, length=LENGTH):
    """Count phases whose first k partial sums are all strictly positive."""
    counts = [0] * length
    for phase in range(len(word)):
        height = 0
        for j in range(length):
            height += 1 if word[(phase+j) % len(word)] == "1" else -1
            if height <= 0:
                break
            counts[j] += 1
    return counts


def means(word, length=LENGTH):
    """Independent check via the forward reflected queue at every phase."""
    totals = [0] * length
    for phase in range(len(word)):
        wait = 0
        for j in range(length):
            wait = max(0, wait + (1 if word[(phase+j) % len(word)] == "1" else -1))
            totals[j] += wait
    return [Fraction(t, len(word)) for t in totals]


def bounds(length=LENGTH):
    """Sharp at every horizon 1..96. Inequalities continue to hold beyond."""
    if length < 0:
        raise ValueError("negative horizon")
    prefix = (8, 4, 4, 3)
    fixed = sum(prefix[:length])
    lower = sum((8, 4, 4, 3, 3, 1, 1)[:length])
    return Fraction(lower, 16), Fraction(fixed + 3 * max(0, length-4), 16)


def verify():
    step_size = durations("fixed")[1] - PERIOD
    if PERIOD - durations("fixed")[0] != step_size:
        raise AssertionError("increments must be symmetric")
    for side, word in enumerate((LOW, high_word())):
        expected = {"".join(bits): len(word)//16 for bits in product("01", repeat=4)}
        if clips(word) != expected:
            raise AssertionError("non-uniform four-letter law")
        q = survival(word)
        values = means(word)
        for k, value in enumerate(values, 1):
            if value != Fraction(sum(q[:k]), len(word)) or value != bounds(k)[side]:
                raise AssertionError((k, value))
        print("period", len(word), "counts", q[:8], "last", q[-1],
              "units", values[-1], "minutes", values[-1] * step_size)


if __name__ == "__main__":
    verify()
