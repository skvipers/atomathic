"""The two-symbol transfer in R798 fixes two unavoidable suffix widths."""
from itertools import product
import unittest

from experiments.logic import nested_depth_memory as memory, nested_observer as obs


def odd_extension(prefix,size):
    return prefix+bytes((1^sum(prefix)%2,))+bytes(size-len(prefix)-1)


def tail_cases(g,r,late):
    """For each row, all columns share a transfer and a prefix after step L."""
    h = g+r
    L,J = obs.period(h),1<<g

    def high(d,u):
        # Even the largest depth can have a high tag already set.
        mark = odd_extension(u,4*J)
        return mark+bytes(L-len(mark)) if d==h else odd_extension(u,obs.period(d))

    def unmarked(u,x,y):
        prefix = u+bytes((sum(u)%2,))
        return prefix+bytes(L-len(prefix)-3)+bytes((1^x^y,x,y))

    if late:
        endings = [bytes((b,)) for b in (0,1)]
        for d in range(1,g):
            p = obs.period(d)
            for b in (0,1):
                period = bytes((1-b,))+bytes(p-4)+bytes((b,0,0))
                row = [(d,period) if v==b else (g,(period*(2*J//p))[:-3]+bytes((v,0,0)))
                       for v in (0,1)]
                yield r+2,row
        u = bytes(J-1)+bytes((1,))+bytes(J-3)
        yield r,[(g,u+bytes((v,v,0))) for v in (0,1)]
    else:
        def head(y,p):
            return (bytes((1^p,0,p^y,y))*(J//4))[:-2]

        endings = [bytes((y,))+head(y,p) for y,p in product(range(2),repeat=2)]
        for x,y,p in product(range(2),repeat=3):
            row = []
            for end in endings:
                u = head(y,p)+bytes((x,))+end
                if end[0]!=y:
                    row.append((h,unmarked(u,x,y)))
                elif sum(end[1:])%2!=p:
                    row.append((g,u+bytes((x,y))))
                elif x==p^y:
                    row.append((1,u[:4]))
                else:
                    row.append((g-1,u[:J]))
            yield r+2+2*y+(x^y),row
        for y in (0,1):
            row = []
            for end in endings:
                u = bytes(J-1)+end
                x = 1^y^(sum(u)%2)
                row.append((g,u+bytes((x,y))) if end[0]!=y else (h,unmarked(u,x,y)))
            yield r+y,row
    for d in range(g+1,h+1):
        yield h-d,[(d,high(d,bytes(2*J-2-len(end))+end)) for end in endings]


class DepthTailTests(unittest.TestCase):
    def test_forced_rows(self):
        for g in range(3,7):
            r,h = 5,5+g
            L,J = obs.period(h),1<<g
            rules = list(memory.two_symbol(h,g,0))
            self.assertEqual(len(rules),L+2*J-2)
            limit = r+max(10,2*g-1)
            for late in (False,True):
                cut = len(rules)-1 if late else L+J-1
                signatures,states = set(),set()
                endings = None
                for transfer,row in tail_cases(g,r,late):
                    prefixes,arrived = set(),set()
                    current = []
                    for d,word in row:
                        self.assertEqual(len(word),obs.period(d))
                        self.assertEqual(sum(word)%2,1)
                        data = (word*(1+len(rules)//len(word)))[:len(rules)]
                        if g==3:
                            actual = obs.observe(obs.from_word(word),len(data))
                            self.assertEqual(bytes(actual),data)
                        prefixes.add(data[L:cut])
                        current.append(data[cut:])
                        s = 0
                        for i,(step,b) in enumerate(zip(rules,data),1):
                            s = step(s,b)
                            if i==L:
                                self.assertEqual(s,transfer)
                            if i==cut:
                                arrived.add(s)
                            if i>=L:
                                self.assertTrue(0<=s<limit)
                        self.assertEqual(h-s,d)
                    if endings is None:
                        endings = current
                    self.assertEqual(current,endings)
                    self.assertEqual(len(prefixes),1)
                    self.assertEqual(len(arrived),1)
                    states.update(arrived)
                    signatures.add(tuple(d for d,_ in row))
                forced = r+(2*g-1 if late else 10)
                self.assertEqual(len(states),forced)
                self.assertEqual(len(signatures),forced)


if __name__=="__main__":
    unittest.main()
