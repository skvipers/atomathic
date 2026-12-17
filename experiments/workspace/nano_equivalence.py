"""R688. Compare closed arithmetic continuations on a small signed grid."""
import ast
import json
import re
from functools import lru_cache
from itertools import product

from . import nano_expression as expr

GRID = tuple(product((-7, -3, -1, 1, 2, 5), repeat=2))  # nonzero a, b


def value(node, variables):
    if isinstance(node, ast.Name):
        return variables[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -value(node.operand, variables)
    if isinstance(node, ast.BinOp):
        left = value(node.left, variables)
        right = value(node.right, variables)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return (-1 if left*right < 0 else 1)*(abs(left)//abs(right))
    raise ValueError("outside expression grammar")


@lru_cache(maxsize=None)
def signature(text):
    if not re.fullmatch(r"[abc ()+*/-]+", text):
        return None
    try:
        tree = ast.parse(text.strip(), mode="eval").body
        return tuple(value(tree, dict(a=a, b=b, c=c))
                     for a, b in GRID for c in (-4, -1, 0, 1, 3))
    except (SyntaxError, ValueError, ZeroDivisionError, KeyError):
        return None


def audit(rows):
    tasks = list(expr.tasks())[expr.TRAIN:]
    valid, matches, extra = 0, 0, []
    for i, (tail, task) in enumerate(zip(rows, tasks, strict=True)):
        body, closed, _ = tail.partition("}")
        if not closed:
            continue
        observed = signature(body)
        valid += observed is not None
        if observed is not None and observed == signature(task["expr"]):
            matches += 1
            if body.split() != task["expr"].split():
                extra.append(i)
    return valid, matches, extra


if __name__ == "__main__":
    for method, rows in json.loads(expr.RESULT.read_text(encoding="utf-8")).items():
        print(method, *audit(rows))
