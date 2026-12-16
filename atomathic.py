"""Synchronous rewriting of a finite line of particles. Python 3.10+."""

import argparse
from collections.abc import Iterator
from dataclasses import dataclass
from string import ascii_letters


@dataclass(frozen=True)
class Frame:
    state: str
    exchanges: int = 0
    births: str = ""


def step(state: str, *, emit: bool = False) -> Frame:
    """Lowercase moves right through uppercase. Read only the old state."""
    out = []
    births = []
    exchanges = 0
    i = 0
    while i < len(state):
        x = state[i]
        if x.islower() and i + 1 < len(state) and state[i + 1].isupper():
            gate = state[i + 1]
            out.extend((gate, x))
            exchanges += 1
            if emit and x != "z" and x.upper() == gate:
                child = chr(ord(x) + 1)
                out.append(child)
                births.append(child)
            i += 2
        else:
            out.append(x)
            i += 1
    return Frame("".join(out), exchanges, "".join(births))


def simulate(state: str, *, emit: bool = False, limit: int = 10_000) -> Iterator[Frame]:
    """Yield the initial state and each active tick, including the final state."""
    if any(x not in ascii_letters for x in state):
        raise ValueError("Используйте только латинские буквы a–z и A–Z")
    if len(state) > limit:
        raise ValueError(f"Превышен предел в {limit} частиц")
    yield Frame(state)
    while True:
        frame = step(state, emit=emit)
        if not frame.exchanges:
            return
        if len(frame.state) > limit:
            raise ValueError(f"Превышен предел в {limit} частиц")
        yield frame
        state = frame.state


def main():
    parser = argparse.ArgumentParser(description="Атоматематика на одномерной ленте")
    parser.add_argument("state", nargs="?", default="aaAAA", help="начальная лента")
    parser.add_argument("--emit", action="store_true", help="включить рождение частиц")
    parser.add_argument("--quiet", action="store_true", help="вывести только итоги")
    args = parser.parse_args()
    total = 0
    if not args.quiet:
        print("Такт  Обмены  Родились  Лента")
    try:
        for tick, frame in enumerate(simulate(args.state, emit=args.emit)):
            total += frame.exchanges
            if not args.quiet:
                print(f"{tick:4}  {frame.exchanges:6}  {frame.births or '-':8}  {frame.state}")
    except ValueError as exc:
        parser.error(str(exc))
    print(f"Тактов {tick}, обменов {total}")
    print("Осталось", " ".join(f"{x}={frame.state.count(x)}" for x in sorted(set(frame.state))))


if __name__ == "__main__":
    main()
