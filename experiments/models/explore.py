"""Fit small polynomial hypotheses to observations, outside the simulator."""

from collections import defaultdict
from fractions import Fraction
from itertools import product
from math import prod

from atomathic import simulate


def observe(state, emit):
    exchanges = 0
    for ticks, frame in enumerate(simulate(state, emit=emit)):
        exchanges += frame.exchanges
    return {"обмены": exchanges, "такты": ticks,
            "b": frame.state.count("b"), "c": frame.state.count("c")}


# Coefficients in ascending powers of x of the three Lagrange basis
# polynomials on 1, 2, 3. Each row has a common denominator of two.
BASIS = {1: (6, -5, 1), 2: (-6, 8, -2), 3: (2, -3, 1)}


def fit(samples):
    """Interpolate a tensor grid. No candidate operations or target formulas."""
    dims = len(next(iter(samples)))
    coefficients = defaultdict(Fraction)
    for point in product(BASIS, repeat=dims):
        for powers in product(range(3), repeat=dims):
            weight = prod(BASIS[x][p] for x, p in zip(point, powers))
            coefficients[powers] += Fraction(samples[point] * weight, 2 ** dims)
    return {p: c for p, c in coefficients.items() if c}


def predict(model, point):
    return sum(c * prod(x ** p for x, p in zip(point, powers))
               for powers, c in model.items())


def formula(model):
    terms = []
    for powers, c in sorted(model.items(), reverse=True):
        variables = "*".join(v if p == 1 else f"{v}^{p}"
                             for v, p in zip("xyz", powers) if p)
        factor = "" if abs(c) == 1 and variables else str(abs(c))
        term = "*".join(filter(None, (factor, variables)))
        terms.append(("- " if c < 0 else "+ ") + term)
    return " ".join(terms).removeprefix("+ ") or "0"


def experiment(name, dims, build, emit, metrics):
    print(name)
    data = {point: observe(build(*point), emit) for point in product(range(7), repeat=dims)}
    for metric in metrics:
        samples = {point: obs[metric] for point, obs in data.items()}
        model = fit(samples)
        checks = [p for p in data if min(p) > 0 and max(p) > 3]
        failure = next((p for p in checks if predict(model, p) != samples[p]), None)
        if failure:
            print(f"  {metric}: гипотеза отклонена при {failure}, "
                  f"прогноз {predict(model, failure)}, факт {samples[failure]}")
            continue
        edge = [p for p in data if 0 in p]
        misses = sum(predict(model, p) != samples[p] for p in edge)
        print(f"  {metric} = {formula(model)}  |  проверено вне выборки {len(checks)}, "
              f"ошибок на нулевой границе {misses}/{len(edge)}")


if __name__ == "__main__":
    experiment("Обмены, a^x A^y", 2, lambda x, y: "a"*x + "A"*y,
               False, ("обмены", "такты"))
    experiment("Рождение, a^x A^y B^z", 3, lambda x, y, z: "a"*x + "A"*y + "B"*z,
               True, ("b", "c", "такты"))
    experiment("Рождение, a (AB)^x", 1, lambda x: "a" + "AB"*x,
               True, ("b", "c"))
