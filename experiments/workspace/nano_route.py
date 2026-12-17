"""R735–736. Predict the order of the quantities before using the R732 readout."""
import argparse
import json
from itertools import permutations
from pathlib import Path

import numpy as np

from . import nano_roles as roles

joint = roles.joint
RESULT = joint.expr.base.TRIALS / "nano_route.json"
FRESH = (
    ("Нужно {x} билетов. В продаже {y}.", "В продаже {y}. Нужно {x} билетов.", "Билетов не хватает?"),
    ("Скорость {x} км/ч. Ограничение {y} км/ч.", "Ограничение {y} км/ч. Скорость {x} км/ч.", "Водитель нарушил правило?"),
    ("Подключено {x} устройств. Доступно всего {y} портов.", "Доступно всего {y} портов. Подключено {x} устройств.", "Устройств больше, чем портов?"),
    ("Израсходовано {x} литров. Норма {y} литров.", "Норма {y} литров. Израсходовано {x} литров.", "Есть перерасход?"),
)
SPLITS = roles.SPLITS + ("fresh",)


def cases(split):
    if split != "fresh":
        yield from roles.cases(split)
        return
    for k,family in enumerate(FRESH,12):
        for x,y in permutations(range(11,26,2),2):
            for order in range(2):
                prompt = family[order].format(x=x,y=y)+" "+family[2]+joint.SUFFIX
                yield k,x,y,order,prompt


def ordered(h,order):
    pos = np.stack((order,1-order),axis=1)
    return h[np.arange(len(h))[:,None],pos].reshape(len(h),-1)


def run(cache):
    rows = [r for s in SPLITS for r in cases(s)]
    h = roles.extract(cache,rows)
    train = list(cases("train"))
    n = len(train)
    target = np.array([int(x>y) for _,x,y,_,_ in train])
    order = np.array([r[3] for r in train])
    labeled = ordered(h[:n],order)
    predicted = {"omi":joint.classify(h[:,:2].reshape(len(h),-1),order),
                 "text":joint.classify(joint.expr.base.text_vectors([r[-1] for r in rows]),order)}
    outputs = {}
    for key,seq in {**predicted,"reversed":1-predicted["omi"],
                    "given":np.array([r[3] for r in rows])}.items():
        # The second classifier always trains on the same correctly annotated roles.
        x = np.concatenate((labeled,ordered(h,seq)))
        outputs[key] = joint.classify(x,target)[n:]
    columns = {**outputs,**{"order_"+k:v for k,v in predicted.items()}}
    return {s:{key:v[i*n:(i+1)*n].tolist() for key,v in columns.items()}
            for i,s in enumerate(SPLITS)}


def measures(data,split):
    rows = list(cases(split))
    y = np.array([int(x>limit) for _,x,limit,_,_ in rows])
    order = np.array([r[3] for r in rows])
    stats = {}
    for key,bits in data[split].items():
        ok = (np.array(bits)==(order if key.startswith("order_") else y)).reshape(4,56,2)
        stats[key] = [int(ok.sum()),int(ok.all(axis=2).sum()),*ok.sum(axis=(1,2)).tolist()]
    return stats


def calibrate(data,split):
    """Try every probe in each story. Drop both probe values from evaluation."""
    rows = list(cases(split))
    out = []
    for start in range(0,len(rows),112):
        counts = dict(total=0,base=0,single=0,paired=0,flips=0)
        for i in range(start,start+112,2):
            _,x,y,_,_ = rows[i]
            wrong = [data[split]["order_omi"][i+k]!=k for k in (0,1)]
            counts["flips"] += int(all(wrong))
            for j in range(start,start+112):
                _,a,b,_,_ = rows[j]
                if {x,y}.intersection((a,b)):
                    continue
                base = int(data[split]["omi"][j]==int(a>b))
                rev = int(data[split]["reversed"][j]==int(a>b))
                counts["total"] += 1
                counts["base"] += base
                counts["single"] += sum(rev if w else base for w in wrong)/2
                counts["paired"] += rev if all(wrong) else base
        out.append(counts)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path)
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    if args.save and not args.cache:
        p.error("--save requires --cache")
    result = run(args.cache) if args.cache else json.loads(RESULT.read_bytes())
    original = json.loads(roles.RESULT.read_bytes())
    for s in roles.SPLITS:
        if result[s]["given"] != original[s]["roles"]:
            raise ValueError("R732 did not reproduce")
    if args.save:
        RESULT.write_text(json.dumps(result,separators=(",",":"))+"\n",encoding="utf-8")
    for s in SPLITS:
        print(s,measures(result,s))
        print(calibrate(result,s))
