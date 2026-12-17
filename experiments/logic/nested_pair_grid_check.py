"""Independent R757 columns, all answers and packet sizes for R802."""
import argparse
from collections import Counter

from . import nested_pair_grid as grid, nested_pairs_check as direct


def verify(depth):
    plan = grid.Plan(depth)
    first,second = plan.budget()
    fixed = plan.first()
    probes = frozenset(fixed)
    if len(probes)!=len(fixed) or len(probes)!=first:
        raise AssertionError("Wrong first length")
    maxima = Counter()
    for errors,value in direct.cases(direct.traces(depth)):
        called = []

        def ask(registers):
            current = frozenset(registers)
            if not called:
                if current!=probes:
                    raise AssertionError("First packet depends on errors")
                new = current
            else:
                new = current-probes
            if len(called)>=2 or (called and len(new)>second):
                raise AssertionError((depth,errors,called,len(new)))
            if any(not 1<=t<2*plan.n for t in new):
                raise AssertionError((depth,errors,"invalid register"))
            called.append(len(new))
            return {t:(value>>t)&1 for t in current}

        recovered = grid.solve(plan,ask)
        if recovered!=errors:
            raise AssertionError((depth,errors,recovered))
        maxima[sum(called)] += 1
    count = 2*plan.n**2-plan.n+1
    if sum(maxima.values())!=count:
        raise AssertionError("Some errors not visited")
    return count,max(maxima),maxima[max(maxima)]


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,nargs="+",default=[4,5,6,7])
    args = parser.parse_args()
    for d in args.depth:
        print("D / versions / worst / attained by",d,*verify(d),flush=True)
