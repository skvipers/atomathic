"""Direct checks of R767 using leaf masks from the actual R757 decoder."""
import argparse
from functools import lru_cache
from itertools import product
import json

from . import nested_noisy as noisy, nested_decode as decoder
from ..paths import CERTIFICATES

PROGRAM = CERTIFICATES / "nested_noisy6.json"


@lru_cache(None)
def replies(depth):
    """Truthful replies for all j, including clean j=0, without interval formulas."""
    delta = bytearray((2<<depth)-1)
    masks = []
    for j in range(len(delta)+1):
        if j:
            delta[j-1] = 1
        masks.append(bytes(decoder.mixed(delta)[1]))
        if j:
            delta[j-1] = 0
    return tuple(masks)


def run(depth,rounds,j,lie=None):
    """Lie is a one-based occurrence in the transcript or None for truthful replies."""
    mask = replies(depth)[j]
    calls = []
    used = 0

    def probe(batch):
        nonlocal used
        bits = [mask[s-1] for s in batch]
        if lie is not None and used<lie<=used+len(batch):
            bits[lie-used-1] ^= 1
        used += len(batch)
        calls.append((batch,tuple(bits)))
        return bits

    found = noisy.locate(depth,rounds,probe)
    if found!=(j or None) or (rounds is not None and len(calls)>rounds):
        raise AssertionError((depth,rounds,j,lie,calls,found))
    return calls,used


def verify(depth,rounds):
    """Before its first and only lie each run follows the truthful path."""
    worst = checks = 0
    for j in range(2<<depth):
        _,used = run(depth,rounds,j)
        checks += used+1
        worst = max(worst,used)
        for lie in range(1,used+1):
            worst = max(worst,run(depth,rounds,j,lie)[1])
    if worst!=noisy.cost(depth,rounds):
        raise AssertionError((depth,rounds,worst))
    return worst,checks


def certificate():
    """Compile the optimal 6-level, 9-round strategy into a compact DAG."""
    data = {"depth":6,"rounds":9,"budget":noisy.cost(6,9),"nodes":[]}
    masks = replies(6)
    seen = {}

    def emit(t,r,alive,spent):
        if not alive and not spent:
            return -1
        if len(alive)+len(spent)==1:
            return next(iter(alive|spent))
        cuts = noisy.first(6,r,t) if len(alive)==128 else noisy._next(t,r,64,alive,spent)
        leaves = tuple((i-1)%64+1 for i in cuts)
        children = []
        for word in product((0,1),repeat=len(leaves)):
            distances = {j:sum(masks[j][s-1]!=b for s,b in zip(leaves,word))
                         for j in alive|spent}
            a = {j for j in alive if distances[j]==0}
            b = {j for j in spent if distances[j]==0}|{j for j in alive if distances[j]==1}
            children.append(emit(t-len(leaves),r-1,a,b))
        key = leaves,tuple(children)
        if key not in seen:
            seen[key] = 128+len(seen)
            data["nodes"].append([list(leaves),children])
        return seen[key]

    data["root"] = emit(data["budget"],9,set(range(128)),set())
    return data


def check_certificate(data):
    """Independent replay on every truthful path and at every possible first lie."""
    if (data["depth"],data["rounds"],data["budget"])!=(6,9,11):
        raise AssertionError("Wrong costs")
    nodes = data["nodes"]
    for i,(leaves,children) in enumerate(nodes,128):
        if not leaves or not all(1<=s<=64 for s in leaves):
            raise AssertionError(("leaves",i))
        if len(children)!=1<<len(leaves) or not all(-1<=c<i for c in children):
            raise AssertionError(("children",i))
    count = calls = steps = 0
    visited = set()
    for j,mask in enumerate(replies(6)):
        def replay(lie):
            nonlocal count,calls,steps
            used = rounds = 0
            node = data["root"]
            while node>=128:
                visited.add(node)
                leaves,children = nodes[node-128]
                code = 0
                for s in leaves:
                    used += 1
                    code = 2*code+(mask[s-1]^(used==lie))
                node = children[code]
                rounds += 1
            if node!=j or used>11 or rounds>9:
                raise AssertionError((j,lie,node,used,rounds))
            count += 1
            calls = max(calls,used)
            steps = max(steps,rounds)
            return used

        for lie in range(1,replay(None)+1):
            replay(lie)
    if len(visited)!=len(nodes):
        raise AssertionError("Unreachable nodes")
    return count,calls,steps


class Literal:
    """Independent minimax on the raw R757 matrix. No geometric assumptions."""

    def __init__(self,depth):
        if depth>4:
            raise ValueError("Full multiset enumeration restricted to D<=4")
        self.n = 1<<depth
        masks = replies(depth)
        self.columns = tuple(sum(row[i]<<j for j,row in enumerate(masks))
                             for i in range(self.n))

    @lru_cache(None)
    def columns_for(self,s):
        # Equivalent or complementary questions on s can be represented
        # by a single column. Constant questions have an uninformative branch.
        return tuple(sorted({min(c&s,s^(c&s)) for c in self.columns}-{0}))

    def last(self,alive,spent,t):
        """A last batch must separate every pair beyond their two lie budgets."""
        s = alive|spent
        leaves = self.columns_for(s)
        rows = {j:sum(((c>>j)&1)<<i for i,c in enumerate(leaves))
                for j in range(2*self.n) if s>>j&1}
        needs = {}
        for j,u in rows.items():
            for h,v in rows.items():
                if j<h:
                    amount = 1+((alive>>j)&1)+((alive>>h)&1)
                    needs[u^v] = max(needs.get(u^v,0),amount)

        def cover(rest,t):
            if not rest:
                return True
            if not t:
                return False
            pair = min(rest,key=int.bit_count)
            for i in range(len(leaves)):
                if pair>>i&1:
                    reduced = {k:v-(k>>i&1) for k,v in rest.items() if v>(k>>i&1)}
                    if cover(reduced,t-1):
                        return True
            return False

        return cover(needs,t)

    @lru_cache(None)
    def can(self,alive,spent,t,r):
        if (alive|spent).bit_count()<=1:
            return True
        if not r or (t+1)*alive.bit_count()+spent.bit_count()>1<<t:
            return False
        if r==1:
            return self.last(alive,spent,t)
        leaves = self.columns_for(alive|spent)

        def expand(children,index,copies,width):
            left = t-width-1
            for i in range(index,len(leaves)):
                if i==index and copies==3:
                    continue
                c = leaves[i]
                sub = set()
                for x,y in children:
                    a0,b0 = x&~c,(y&~c)|(x&c)
                    a1,b1 = x&c,(y&c)|(x&~c)
                    # Even full feedback cannot repair a partial answer
                    # that already needs more transcripts than remain.
                    if ((left+1)*a0.bit_count()+b0.bit_count()>1<<left or
                            (left+1)*a1.bit_count()+b1.bit_count()>1<<left):
                        break
                    if a0|b0:
                        sub.add((a0,b0))
                    if a1|b1:
                        sub.add((a1,b1))
                else:
                    if all(self.can(x,y,left,min(left,r-1)) for x,y in sub):
                        return True
                    if r<t and left>0 and expand(sub,i,copies+1 if i==index else 1,width+1):
                        return True
            return False

        return expand({(alive,spent)},0,0,0)

    def value(self,alive,spent,rounds):
        for t in range(3*self.n+1):
            if self.can(alive,spent,t,min(t,rounds)):
                return t
        raise AssertionError("Triple repetition must work")

    def cost(self,rounds):
        return self.value((1<<(2*self.n))-1,0,rounds)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=6)
    parser.add_argument("--rounds",type=int)
    parser.add_argument("--error",type=int)
    parser.add_argument("--lie",type=int)
    parser.add_argument("--exhaustive",action="store_true")
    parser.add_argument("--matrix",action="store_true")
    parser.add_argument("--certificate",action="store_true")
    args = parser.parse_args()
    if args.certificate:
        result = certificate()
        print("transcripts / checks / rounds",check_certificate(result))
        PROGRAM.write_text(json.dumps(result,separators=(",",":"))+"\n",encoding="utf-8",newline="\n")
        print("nodes",len(result["nodes"]),"bytes",PROGRAM.stat().st_size)
    elif args.matrix:
        if not 1<=args.depth<=4:
            parser.error("--matrix requires --depth between 1 and 4")
        model = Literal(args.depth)
        targets = (args.rounds,) if args.rounds else range(3,noisy.cost(args.depth)+1)
        for r in targets:
            value = noisy.cost(args.depth,r)
            full = (1<<(2*model.n))-1
            lower = model.can(full,0,value-1,r)
            upper = model.can(full,0,value,r)
            if lower or not upper:
                raise AssertionError((args.depth,r,value,lower,upper))
            print("rounds",r,"optimum",value,flush=True)
    elif args.exhaustive:
        for d in range(1,args.depth+1):
            literal = Literal(d) if d<=3 else None
            for r in range(1,noisy.sphere(d)+2):
                cost,checks = verify(d,r)
                if literal and literal.cost(r)!=cost:
                    raise AssertionError(("Literal",d,r,cost,literal.cost(r)))
                print("D",d,"rounds",r,"checks",cost,"transcripts",checks,flush=True)
    else:
        if args.depth<1 or args.rounds is not None and args.rounds<1:
            parser.error("depth and number of rounds must be positive")
        j = args.error if args.error is not None else min(86,(2<<args.depth)-1)
        if not 0<=j<2<<args.depth:
            parser.error("reading index outside the prefix")
        calls,total = run(args.depth,args.rounds,j,args.lie)
        for leaves,bits in calls:
            print(leaves,bits)
        print("used",total,"worst",noisy.cost(args.depth,args.rounds))
