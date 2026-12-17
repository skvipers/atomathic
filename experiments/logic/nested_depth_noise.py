"""R731, R791–793. Infer a bounded unknown depth despite insertions, losses and flips."""
import argparse
from dataclasses import dataclass

from . import nested_observer as observer


@dataclass(frozen=True)
class Counter:
    """Worst-case window for any unknown depth in 1..maximum, maximum >= 2."""
    maximum: int
    losses: int = 0
    flips: int = 0
    insertions: int = 0

    def __post_init__(self):
        if type(self.maximum) is not int or self.maximum<2:
            raise ValueError("Need at least two possible depths")
        if any(type(t) is not int or t<0 for t in (self.losses,self.flips,self.insertions)):
            raise ValueError("Nonnegative integer noise budgets required")

    @property
    def length(self):
        return observer.period(self.maximum)

    @property
    def copies(self):
        return self.losses+2*self.flips+self.insertions+1

    @property
    def emitted(self):
        return self.copies*self.length

    @property
    def received(self):
        return self.emitted-self.losses+self.insertions

    def depth(self,weight):
        """For the received prefix, or all output from exactly emitted source bits."""
        if type(weight) is not int or weight<0:
            raise ValueError("Invalid weight")
        w = (weight+self.losses+self.flips)//self.copies
        if not 0<w<self.length:
            raise ValueError("Weight incompatible with any depth")
        d = self.maximum-((w&-w).bit_length()-1)
        if d<1:
            raise ValueError("Weight incompatible with any depth")
        return d

    def read(self,stream):
        """Only consume the required number of received bits. Store no history."""
        weight = 0
        for i,b in enumerate(stream,1):
            if b not in (0,1):
                raise ValueError("Binary observations required")
            weight += b
            if i==self.received:
                return self.depth(weight)
        raise ValueError("Insufficient observations for a worst-case guarantee")

    def collision(self,smaller):
        """Two realizable words and a common corrupted prefix just below the bound.

        This witness materializes both trees. Large-depth bounds and depth(weight)
        are independent of this finite demonstration.
        """
        p = observer.period(smaller)
        if smaller>=self.maximum:
            raise ValueError("A strictly smaller competing depth is required")
        small = bytes([1])+bytes(p-1)
        large = bytearray(small*(self.length//p))
        large[-1] = 1
        tables = []
        for j,word in enumerate((small,large)):
            tree = observer.from_word(word)
            out = bytearray()
            for i,b in enumerate(observer.observe(tree,self.emitted-1),1):
                if i%self.length:
                    out.append(b)
                    continue
                if b!=j:
                    raise AssertionError(("Wrong boundary value",i,b,j))
                rank = i//self.length-1-self.losses
                if rank<0:
                    continue
                if rank<2*self.flips:
                    out.append(b^(rank//self.flips==j))
                elif j:
                    out.extend((0,b))
                else:
                    out.extend((b,1))
            tables.append(out)
        if tables[0]!=tables[1] or len(tables[0])!=self.received-1:
            raise AssertionError("Invalid common prefix")
        return small,bytes(large),tables[0]


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maximum",type=int,default=7)
    parser.add_argument("--losses",type=int,default=1)
    parser.add_argument("--flips",type=int,default=0)
    parser.add_argument("--insertions",type=int,default=0)
    parser.add_argument("--witness",type=int)
    args = parser.parse_args()
    model = Counter(args.maximum,args.losses,args.flips,args.insertions)
    print("period / repetitions / source slots / received",model.length,model.copies,model.emitted,model.received)
    if args.witness is not None:
        if model.emitted>1000000:
            parser.error("Use a smaller demo to materialize the collision")
        s,l,prefix = model.collision(args.witness)
        print("competing depths",args.witness,args.maximum,"common received length",len(prefix))
        if len(prefix)<100:
            print("common prefix","".join(map(str,prefix)))
