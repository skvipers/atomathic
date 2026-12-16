"""Exact counts for 48407003-56474031 with seed 12 on the open line.

See RESONANCE.md. Bit zero denotes the leftmost block of the encoded tail.
"""
import argparse

CODE = "48407003-56474031"
SEED = "12"
INITIAL = ((1, 1), (2, 1), (4, 2), (6, 2), (9, 5), (11, 2), (14, 6), (13, 4))


def counts(t: int) -> tuple[int, int]:
    """Return populations of species 1 and 2, without unfolding t time steps."""
    if type(t) is not int or t < 0:
        raise ValueError("Такт должен быть неотрицательным целым числом.")
    if t < 8:
        return INITIAL[t]

    m, r = divmod(t, 8)
    copies = 1 << (m - 1).bit_count()
    run_length = m & -m  # 2 raised to the number of trailing ones in m-1
    adjacent = copies - copies // run_length

    pattern = 0b00110101  # Q_8, read from the least significant bit
    for _ in range(r):
        pattern ^= pattern << 1
    overlap = (pattern & (pattern >> 8)).bit_count()
    weight = copies * pattern.bit_count() - 2 * adjacent * overlap
    # Remove the auxiliary bits and restore the fixed prefix.
    if t % 2:
        blocks = weight - 2
        return 10 + 3*blocks, 3 + blocks
    blocks = weight - 1
    return 6 + 3*blocks, 4 + blocks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Точный подсчёт частиц «Резонанса»")
    parser.add_argument("ticks", type=int, nargs="+")
    for tick in parser.parse_args().ticks:
        if tick < 0:
            parser.error("Такт не может быть отрицательным.")
        a, b = counts(tick)
        print(f"t = {tick}   N₁ = {a}   N₂ = {b}   N = {a+b}")
